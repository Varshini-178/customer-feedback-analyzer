"""Route tests use a stand-in analysis service (see conftest.py) so they run fast.
They test OUR code: validation, templates, sessions, exports, error pages."""
import csv
import io
import json

from services.base_model import ModelError
from tests.conftest import FakeFeedbackService, post


def test_pages_load(client):
    for url in ["/", "/analyze", "/bulk", "/history", "/bulk/results", "/health", "/sample.csv"]:
        response = client.get(url)
        assert response.status_code == 200, url


def test_home_shows_empty_state_then_real_counts(client):
    assert b"No reviews analyzed yet" in client.get("/").data
    post(client, "/analyze", {"review": "I love this"})
    post(client, "/analyze", {"review": "This is terrible"})
    html = client.get("/").data.decode()
    assert "No reviews analyzed yet" not in html
    assert "Reviews analyzed" in html


def test_single_review_success(client, fake_service):
    response = post(client, "/analyze", {"review": "I love this phone"})
    html = response.data.decode()
    assert response.status_code == 200
    assert "I love this phone" in html
    assert "Positive" in html and "Joy" in html
    assert "not certain knowledge" in html
    assert fake_service.calls == [["I love this phone"]]


def test_single_review_empty_rejected(client, fake_service):
    response = post(client, "/analyze", {"review": "   "})
    assert response.status_code == 400
    assert b"Please enter a review" in response.data
    assert fake_service.calls == []  # models were never called


def test_single_review_too_long_rejected(client):
    response = post(client, "/analyze", {"review": "a" * 1001})
    assert response.status_code == 400
    assert b"too long" in response.data


def test_html_in_review_is_escaped(client):
    response = post(client, "/analyze", {"review": "<script>alert('xss')</script> great"})
    html = response.data.decode()
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html


def test_csrf_token_required(client):
    response = client.post("/analyze", data={"review": "I love it"})  # no token
    assert response.status_code == 400
    assert b"form session" in response.data


def test_model_failure_shows_friendly_page_without_stack_trace(app):
    app.extensions["feedback_service"] = FakeFeedbackService(error=ModelError("Model offline."))
    client = app.test_client()
    with client.session_transaction() as s:
        s["csrf"] = "test-token"
    response = post(client, "/analyze", {"review": "I love it"})
    html = response.data.decode()
    assert response.status_code == 503
    assert "Model offline." in html
    assert "Traceback" not in html


def test_unexpected_error_hides_details(app):
    app.extensions["feedback_service"] = FakeFeedbackService(error=RuntimeError("secret internal detail"))
    client = app.test_client()
    with client.session_transaction() as s:
        s["csrf"] = "test-token"
    response = post(client, "/analyze", {"review": "I love it"})
    assert response.status_code == 500
    assert b"secret internal detail" not in response.data
    assert b"Traceback" not in response.data


def test_404_page(client):
    response = client.get("/no-such-page")
    assert response.status_code == 404
    assert b"Back to dashboard" in response.data


def _upload(client, content, filename="reviews.csv", column=""):
    return post(
        client,
        "/bulk",
        {"file": (io.BytesIO(content), filename), "column": column},
        content_type="multipart/form-data",
    )


def test_bulk_upload_success_and_results_page(client, fake_service):
    response = _upload(client, b'feedback\n"I love it"\n"It broke"\n"fine"\n')
    assert response.status_code == 303
    page = client.get("/bulk/results").data.decode()
    assert "I love it" in page and "It broke" in page
    assert fake_service.calls == [["I love it", "It broke", "fine"]]


def test_bulk_reports_rejected_rows(client):
    _upload(client, b'feedback\n"Nice"\n\n"!!!"\n')
    page = client.get("/bulk/results").data.decode()
    assert "Rejected rows" in page
    assert "Empty review" in page and "No letters or numbers" in page


def test_bulk_all_rows_invalid_does_not_call_models(client, fake_service):
    response = _upload(client, b"feedback\n\n!!!\n")
    assert response.status_code == 302
    assert fake_service.calls == []
    assert b"nothing was analyzed" in client.get("/bulk/results").data


def test_bulk_rejects_wrong_extension_missing_column_and_empty_file(client):
    assert _upload(client, b"feedback\nhi\n", filename="reviews.txt").status_code == 400
    missing = _upload(client, b"id,text\n1,hello\n")
    assert missing.status_code == 400 and b"was not found" in missing.data
    assert _upload(client, b"").status_code == 400


def test_bulk_without_file(client):
    response = post(client, "/bulk", {}, content_type="multipart/form-data")
    assert response.status_code == 400
    assert b"choose a CSV file" in response.data


def test_bulk_custom_column(client):
    response = _upload(client, b"id,comment\n1,I love it\n", column="comment")
    assert response.status_code == 303


def test_upload_larger_than_limit_is_rejected(client):
    big = b"feedback\n" + b"x" * (2 * 1024 * 1024)  # test app limit is 1 MB
    response = _upload(client, big)
    assert response.status_code == 413
    assert b"too large" in response.data


def test_uploaded_file_content_is_never_executed_or_saved(client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _upload(client, b'feedback\n"=cmd|\' /C calc\'!A0 great"\n')
    assert list(tmp_path.iterdir()) == []  # nothing written to disk


def test_exports_empty_then_filled(client):
    assert client.get("/export/csv").status_code == 404
    assert client.get("/export/json?source=history").status_code == 404

    post(client, "/analyze", {"review": "I love it"})
    post(client, "/analyze", {"review": "It broke"})

    response = client.get("/export/csv?source=history")
    assert response.status_code == 200
    assert "attachment" in response.headers["Content-Disposition"]
    rows = list(csv.DictReader(io.StringIO(response.data.decode("utf-8-sig"))))
    assert [r["review"] for r in rows] == ["It broke", "I love it"]  # newest first

    latest = json.loads(client.get("/export/json").data)
    assert latest["count"] == 1 and latest["results"][0]["review"] == "It broke"


def test_export_validation(client):
    assert client.get("/export/xml").status_code == 404
    post(client, "/analyze", {"review": "I love it"})
    assert client.get("/export/csv?source=bogus").status_code == 400


def test_history_page_and_clear(client):
    post(client, "/analyze", {"review": "I love it"})
    assert b"I love it" in client.get("/history").data
    response = post(client, "/history/clear")
    assert response.status_code == 302
    assert b"No history yet" in client.get("/history").data


def test_security_headers(client):
    headers = client.get("/").headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'self'" in headers["Content-Security-Policy"]


def test_each_browser_session_has_its_own_history(app):
    one, two = app.test_client(), app.test_client()
    for c in (one, two):
        with c.session_transaction() as s:
            s["csrf"] = "test-token"
    post(one, "/analyze", {"review": "I love it"})
    assert b"I love it" in one.get("/history").data
    assert b"I love it" not in two.get("/history").data
