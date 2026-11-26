import pytest

from utils.validators import (
    EmptyExportError,
    ValidationError,
    clean_text,
    validate_column_name,
    validate_csv_filename,
    validate_export_format,
    validate_export_source,
    validate_review_text,
)


def test_valid_review_is_trimmed():
    assert validate_review_text("  Great product!  ", 1000) == "Great product!"


@pytest.mark.parametrize("bad", ["", "   ", "\n\t ", None])
def test_empty_review_rejected(bad):
    with pytest.raises(ValidationError):
        validate_review_text(bad, 1000)


def test_review_without_letters_rejected():
    with pytest.raises(ValidationError):
        validate_review_text("!!! ???", 1000)


def test_too_long_review_rejected():
    with pytest.raises(ValidationError) as info:
        validate_review_text("a" * 1001, 1000)
    assert "too long" in info.value.message.lower()
    assert "1001" in info.value.reason


def test_review_at_exact_limit_accepted():
    assert len(validate_review_text("a" * 1000, 1000)) == 1000


def test_control_characters_removed():
    assert clean_text("hel\x00lo\x07 world") == "hello world"
    assert clean_text("line1\r\nline2") == "line1\nline2"


def test_html_is_kept_as_plain_text_not_executed():
    # Validation does not need to strip HTML: Jinja escapes it when rendered.
    assert validate_review_text("<script>alert(1)</script> bad", 1000).startswith("<script>")


@pytest.mark.parametrize("name", ["data.csv", "DATA.CSV", "my reviews.csv"])
def test_csv_filename_ok(name):
    assert validate_csv_filename(name) == name


@pytest.mark.parametrize("name", ["", None, "data.txt", "data.csv.exe", "data.xlsx", "csv"])
def test_csv_filename_rejected(name):
    with pytest.raises(ValidationError):
        validate_csv_filename(name)


def test_column_name_default_and_custom():
    assert validate_column_name("", "feedback") == "feedback"
    assert validate_column_name("  Comment ", "feedback") == "Comment"
    with pytest.raises(ValidationError):
        validate_column_name("x" * 101, "feedback")


def test_export_validation():
    assert validate_export_format("CSV") == "csv"
    assert validate_export_source(None) == "latest"
    with pytest.raises(EmptyExportError):
        validate_export_format("xml")
    with pytest.raises(ValidationError):
        validate_export_source("everything")
