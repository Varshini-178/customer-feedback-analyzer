"""Single-review analysis and CSV bulk analysis."""
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

from services.feedback_service import build_explanation
from services.history_store import get_or_create_sid
from utils.csv_handler import parse_feedback_csv
from utils.validators import (
    ValidationError,
    validate_column_name,
    validate_csv_filename,
    validate_review_text,
)

analysis_bp = Blueprint("analysis", __name__)

MAX_REJECTED_SHOWN = 50


def _service():
    return current_app.extensions["feedback_service"]


def _store():
    return current_app.extensions["history_store"]


@analysis_bp.route("/analyze", methods=["GET", "POST"])
def analyze():
    if request.method == "GET":
        return render_template("analyze.html", result=None, error=None, review_text="")

    raw_text = request.form.get("review", "")
    try:
        text = validate_review_text(raw_text, current_app.config["MAX_REVIEW_CHARS"])
    except ValidationError as exc:
        # Show the form again with the message. Status 400 = "bad request".
        return render_template("analyze.html", result=None, error=exc.message, review_text=raw_text[:5000]), 400

    # ModelError is handled by the app-level error handler (friendly 503 page).
    result = _service().analyze_texts([text])[0]
    _store().add_results(get_or_create_sid(session), [result], source="single")
    return render_template(
        "analyze.html",
        result=result,
        explanation=build_explanation(result),
        error=None,
        review_text=text,
    )


@analysis_bp.route("/bulk", methods=["GET", "POST"])
def bulk():
    if request.method == "GET":
        return render_template("bulk_analysis.html", error=None, column_value="")

    column_input = request.form.get("column", "")
    try:
        column = validate_column_name(column_input, current_app.config["DEFAULT_CSV_COLUMN"])
        upload = request.files.get("file")
        validate_csv_filename(upload.filename if upload else "")
        parsed = parse_feedback_csv(
            upload.read(),
            column=column,
            max_rows=current_app.config["MAX_CSV_ROWS"],
            max_chars=current_app.config["MAX_REVIEW_CHARS"],
        )
    except ValidationError as exc:  # includes CSVError
        return render_template("bulk_analysis.html", error=exc.message, column_value=column_input[:100]), 400

    if not parsed.rows:
        # Every row was rejected: nothing to send to the models.
        _store().add_results(
            get_or_create_sid(session), [], source="bulk",
            rejected=parsed.rejected, total_rows=parsed.total_rows,
        )
        flash("No valid reviews were found in the file, so nothing was analyzed.", "error")
        return redirect(url_for("analysis.bulk_results"))

    texts = [text for _row, text in parsed.rows]
    results = _service().analyze_texts(texts)
    _store().add_results(
        get_or_create_sid(session),
        results,
        source="bulk",
        rejected=parsed.rejected,
        total_rows=parsed.total_rows,
    )
    # Post/Redirect/Get: refreshing the results page will not re-upload the file.
    return redirect(url_for("analysis.bulk_results"), code=303)


@analysis_bp.get("/bulk/results")
def bulk_results():
    latest = _store().latest(get_or_create_sid(session))
    if latest["source"] != "bulk":
        return render_template("results.html", latest=None, rejected_shown=[], rejected_hidden=0)
    rejected = latest["rejected"]
    return render_template(
        "results.html",
        latest=latest,
        rejected_shown=rejected[:MAX_REJECTED_SHOWN],
        rejected_hidden=max(0, len(rejected) - MAX_REJECTED_SHOWN),
    )
