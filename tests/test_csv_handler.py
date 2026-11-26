import csv
import io
import json

import pytest

from tests.conftest import make_result
from utils.csv_handler import (
    CSVError,
    parse_feedback_csv,
    results_to_csv_bytes,
    results_to_json_bytes,
)


def parse(text, column="feedback", max_rows=500, max_chars=1000, encoding="utf-8"):
    return parse_feedback_csv(text.encode(encoding), column, max_rows, max_chars)


def test_valid_csv():
    parsed = parse('feedback\n"Great product"\n"Terrible service"\n')
    assert [t for _r, t in parsed.rows] == ["Great product", "Terrible service"]
    assert parsed.rejected == []
    assert parsed.total_rows == 2
    assert parsed.rows[0][0] == 2  # header is row 1


def test_commas_and_quotes_inside_reviews_are_preserved():
    parsed = parse('feedback\n"Good, fast, and ""cheap"""\n')
    assert parsed.rows[0][1] == 'Good, fast, and "cheap"'


def test_blank_and_invalid_rows_are_reported_not_dropped_silently():
    parsed = parse('feedback\n"Nice"\n\n"   "\n"!!!"\n"Okay"\n')
    assert [t for _r, t in parsed.rows] == ["Nice", "Okay"]
    reasons = {item["row"]: item["reason"] for item in parsed.rejected}
    assert reasons[3] == "Empty review"
    assert reasons[4] == "Empty review"
    assert reasons[5] == "No letters or numbers"
    assert parsed.total_rows == 5


def test_too_long_row_rejected_with_reason():
    parsed = parse("feedback\n" + "a" * 20 + "\nshort\n", max_chars=10)
    assert [t for _r, t in parsed.rows] == ["short"]
    assert "Too long" in parsed.rejected[0]["reason"]


def test_column_match_is_case_insensitive_and_custom_column():
    parsed = parse("id,Comment\n1,Loved it\n2,Hated it\n", column="comment")
    assert parsed.column == "Comment"
    assert len(parsed.rows) == 2


def test_missing_column_lists_available_columns():
    with pytest.raises(CSVError) as info:
        parse("id,text\n1,hello\n")
    assert "'feedback'" in info.value.message
    assert "'id'" in info.value.message and "'text'" in info.value.message


def test_empty_file():
    with pytest.raises(CSVError):
        parse("")
    with pytest.raises(CSVError):
        parse("   \n")


def test_header_only():
    with pytest.raises(CSVError):
        parse("feedback\n")


def test_malformed_csv_has_friendly_error():
    with pytest.raises(CSVError) as info:
        parse("feedback\n\"unclosed quote\nnext\n")  # unbalanced quotation mark
    assert "not a valid CSV" in info.value.message or "could not be parsed" in info.value.message


def test_inconsistent_columns_error():
    with pytest.raises(CSVError):
        parse("feedback\nok\na,b,c,d\n")


def test_binary_data_rejected():
    with pytest.raises(CSVError):
        parse_feedback_csv(b"feedback\n\x00\x01\x02", "feedback", 500, 1000)


def test_utf16_rejected_with_helpful_message():
    with pytest.raises(CSVError) as info:
        parse("feedback\nhello\n", encoding="utf-16")
    assert "UTF-8" in info.value.message


def test_utf8_bom_and_emoji_supported():
    parsed = parse("feedback\nLove it 😍\n", encoding="utf-8-sig")
    assert parsed.rows[0][1] == "Love it 😍"
    assert parsed.encoding == "utf-8-sig"


def test_windows_excel_cp1252_fallback():
    parsed = parse("feedback\nCafé was great\n", encoding="cp1252")
    assert parsed.rows[0][1] == "Café was great"
    assert parsed.encoding == "cp1252"


def test_too_many_rows_rejected():
    body = "feedback\n" + "\n".join(f"review {i}" for i in range(11))
    with pytest.raises(CSVError) as info:
        parse(body, max_rows=10)
    assert "more than 10" in info.value.message


def test_text_na_is_a_review_not_missing_value():
    parsed = parse("feedback\nNA\n")
    assert parsed.rows[0][1] == "NA"


# ---------- exports ----------

def test_csv_export_fields_and_values():
    data = results_to_csv_bytes([make_result("I love it"), make_result("It broke")])
    assert data.startswith(b"\xef\xbb\xbf")  # UTF-8 BOM for Excel
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    assert len(rows) == 2
    assert rows[0]["review"] == "I love it"
    assert rows[0]["sentiment"] == "positive"
    assert rows[0]["rating"] == "5"
    assert rows[0]["emoji"] == "😄"
    assert rows[1]["emotion"] == "anger"


def test_csv_export_blocks_formula_injection():
    data = results_to_csv_bytes([make_result("=HYPERLINK(\"http://evil\",\"x\") great")])
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    assert rows[0]["review"].startswith("'=")


def test_json_export_structure():
    data = json.loads(results_to_json_bytes([make_result("I love it")], {"sentiment": "m"}))
    assert data["count"] == 1
    assert data["models"] == {"sentiment": "m"}
    assert data["results"][0]["review"] == "I love it"
    assert data["results"][0]["sentiment_confidence"] == 0.9
