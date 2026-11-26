"""Input validation. Pure functions, no Flask and no models, so they are easy to test.

Every function either returns clean data or raises ValidationError with a
message that is safe to show to the user.
"""
import re


class ValidationError(Exception):
    """The user sent something we cannot accept. `message` is safe to display."""

    status_code = 400

    def __init__(self, message, reason=None):
        super().__init__(message)
        self.message = message
        # `reason` is a short phrase used in the "rejected rows" table of a CSV upload.
        self.reason = reason or message


class EmptyExportError(ValidationError):
    """The user asked to download results but there is nothing to download."""

    status_code = 404


# Control characters (except tab and newline) have no place in a review.
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

ALLOWED_EXPORT_FORMATS = ("csv", "json")
ALLOWED_EXPORT_SOURCES = ("latest", "history")


def clean_text(value):
    """Return `value` as a tidy string: no control characters, trimmed."""
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = _CONTROL_CHARS.sub("", value)
    return value.strip()


def validate_review_text(value, max_chars):
    """Check one review and return the cleaned text.

    Rejects: empty or whitespace-only text, text with no letters/digits at all
    (for example "!!!"), and text longer than `max_chars`.
    """
    text = clean_text(value)
    if not text:
        raise ValidationError("Please enter a review before analyzing.", reason="Empty review")
    if not any(ch.isalnum() for ch in text):
        raise ValidationError(
            "The review needs some words (letters or numbers) to analyze.",
            reason="No letters or numbers",
        )
    if len(text) > max_chars:
        raise ValidationError(
            f"The review is too long ({len(text)} characters). The maximum is {max_chars}.",
            reason=f"Too long ({len(text)} characters, maximum {max_chars})",
        )
    return text


def validate_csv_filename(filename):
    """Accept only a non-empty file name that ends with .csv.

    The browser-provided name and content type are NOT trusted for anything
    else: the file is never saved to disk or executed, only parsed as text.
    """
    if not filename or not filename.strip():
        raise ValidationError("Please choose a CSV file to upload.")
    if len(filename) > 255:
        raise ValidationError("The file name is too long.")
    if not filename.lower().endswith(".csv"):
        raise ValidationError("Only .csv files are accepted. Please export your data as CSV.")
    return filename


def validate_column_name(value, default):
    """Return the column name to read, or `default` when the user left it blank."""
    name = clean_text(value)
    if not name:
        return default
    if len(name) > 100:
        raise ValidationError("The column name is too long (maximum 100 characters).")
    return name


def validate_export_format(fmt):
    fmt = (fmt or "").lower()
    if fmt not in ALLOWED_EXPORT_FORMATS:
        raise EmptyExportError("Unknown export format. Choose CSV or JSON.")
    return fmt


def validate_export_source(source):
    source = (source or "latest").lower()
    if source not in ALLOWED_EXPORT_SOURCES:
        raise ValidationError("Unknown export source. Use 'latest' or 'history'.")
    return source
