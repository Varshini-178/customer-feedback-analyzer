"""Safe CSV reading (uploads) and writing (downloads).

Uploaded files are never saved to disk and never executed. They are read into
memory (the upload size limit is enforced by Flask before we get here), decoded
as text and parsed with pandas.
"""
import io
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

import pandas as pd

from utils.validators import ValidationError, clean_text, validate_review_text


class CSVError(ValidationError):
    """The uploaded CSV cannot be used. The message is safe to show to the user."""


@dataclass
class ParsedCSV:
    rows: list = field(default_factory=list)       # [(row_number, clean_text), ...]
    rejected: list = field(default_factory=list)   # [{"row", "reason", "preview"}, ...]
    total_rows: int = 0
    column: str = ""
    encoding: str = ""


# Columns written to downloaded files, in this order.
EXPORT_FIELDS = [
    "review",
    "sentiment",
    "sentiment_confidence",
    "rating",
    "rating_confidence",
    "emotion",
    "emoji",
    "emotion_confidence",
    "analyzed_at",
]


def _decode(raw):
    """Turn bytes into text. Tries UTF-8 first, then Windows-1252 (Excel's default)."""
    if b"\x00" in raw:
        raise CSVError(
            "This file does not look like a plain-text CSV (it contains binary data, "
            "for example UTF-16 or an Excel .xlsx renamed to .csv). "
            "In Excel use 'Save As > CSV UTF-8 (Comma delimited)'."
        )
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise CSVError("Could not read the file's text encoding. Please save it as 'CSV UTF-8'.")


def _preview(value, limit=60):
    text = clean_text(value).replace("\n", " ")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _find_column(columns, wanted):
    target = wanted.strip().lower()
    for name in columns:
        if name.strip().lower() == target:
            return name
    return None


def parse_feedback_csv(raw, column, max_rows, max_chars):
    """Parse uploaded CSV bytes and return a ParsedCSV.

    * Blank or invalid rows are NOT dropped silently: they are listed in
      `rejected` with their row number (the header is row 1) and a reason.
    * Raises CSVError for problems with the file itself (empty, malformed,
      missing column, too many rows).
    """
    if not raw or not raw.strip():
        raise CSVError("The uploaded file is empty.")

    text, encoding = _decode(raw)

    try:
        df = pd.read_csv(
            io.StringIO(text),
            dtype=str,                # keep everything as text, never guess numbers
            keep_default_na=False,    # the text "NA" is a review, not a missing value
            skip_blank_lines=False,   # so row numbers match what Excel shows
            on_bad_lines="error",     # malformed rows stop the upload with a clear message
            nrows=max_rows + 1,       # never read an unlimited number of rows
        )
    except pd.errors.EmptyDataError:
        raise CSVError("The file has no header row or data.") from None
    except pd.errors.ParserError as exc:
        match = re.search(r"line (\d+)", str(exc))
        where = f" near line {match.group(1)}" if match else ""
        raise CSVError(
            f"The file is not a valid CSV{where}: rows have an inconsistent number of "
            "columns or unbalanced quotation marks."
        ) from None
    except Exception:  # any other parser surprise: do not leak internals
        raise CSVError("The file could not be parsed as CSV.") from None

    df.columns = [str(c).strip() for c in df.columns]

    column_name = _find_column(list(df.columns), column)
    if column_name is None:
        shown = ", ".join(f"'{c[:40]}'" for c in list(df.columns)[:10]) or "none"
        raise CSVError(
            f"Column '{column}' was not found. Columns in your file: {shown}. "
            "Rename your column or type its name in the 'Review column' box."
        )

    if len(df) == 0:
        raise CSVError("The file has a header but no data rows.")
    if len(df) > max_rows:
        raise CSVError(
            f"The file has more than {max_rows} data rows. Please split it into smaller files."
        )

    df = df.fillna("")
    parsed = ParsedCSV(total_rows=len(df), column=column_name, encoding=encoding)

    for index, value in enumerate(df[column_name].tolist()):
        row_number = index + 2  # header is row 1, like in a spreadsheet
        try:
            clean = validate_review_text(value, max_chars)
        except ValidationError as exc:
            parsed.rejected.append(
                {"row": row_number, "reason": exc.reason, "preview": _preview(value)}
            )
        else:
            parsed.rows.append((row_number, clean))

    return parsed


def _neutralize_formula(value):
    """Stop spreadsheet apps from treating review text as a formula.

    A review starting with = + - @ could run as a formula when the downloaded
    CSV is opened in Excel ("CSV injection"). A leading apostrophe makes it plain text.
    """
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def results_to_csv_bytes(results):
    """CSV download. UTF-8 with BOM so Excel on Windows shows emoji correctly."""
    df = pd.DataFrame(results, columns=EXPORT_FIELDS)
    df["review"] = df["review"].map(_neutralize_formula)
    for column in ("sentiment_confidence", "rating_confidence", "emotion_confidence"):
        df[column] = df[column].astype(float).round(4)
    return df.to_csv(index=False).encode("utf-8-sig")


def results_to_json_bytes(results, models):
    """JSON download with a small metadata header describing where results came from."""
    records = [{key: item.get(key) for key in EXPORT_FIELDS} for item in results]
    for record in records:
        for key in ("sentiment_confidence", "rating_confidence", "emotion_confidence"):
            if record[key] is not None:
                record[key] = round(float(record[key]), 4)
    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(records),
        "models": models,
        "note": (
            "Confidence values are each model's softmax probability for its chosen label. "
            "They are not guarantees of correctness."
        ),
        "results": records,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
