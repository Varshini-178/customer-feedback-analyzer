"""Home page, history page, sample CSV download and a health check."""
from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    send_from_directory,
    session,
    url_for,
)

from services.history_store import get_or_create_sid

main_bp = Blueprint("main", __name__)


def _store():
    return current_app.extensions["history_store"]


@main_bp.get("/")
def index():
    sid = get_or_create_sid(session)
    return render_template(
        "index.html",
        stats=_store().stats(sid),
        recent=_store().history(sid)[:5],
    )


@main_bp.get("/history")
def history():
    sid = get_or_create_sid(session)
    return render_template("history.html", rows=_store().history(sid), stats=_store().stats(sid))


@main_bp.post("/history/clear")
def clear_history():
    _store().clear(get_or_create_sid(session))
    flash("History cleared.", "success")
    return redirect(url_for("main.history"))


@main_bp.get("/sample.csv")
def sample_csv():
    return send_from_directory(
        current_app.config["SAMPLE_DATA_DIR"],
        "sample_feedback.csv",
        as_attachment=True,
        mimetype="text/csv",
    )


@main_bp.get("/health")
def health():
    # Does not touch the models, so it answers instantly (useful for hosting checks).
    return {"status": "ok"}
