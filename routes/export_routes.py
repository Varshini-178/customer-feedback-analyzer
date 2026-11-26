"""CSV and JSON downloads, generated from real analysis results."""
from datetime import datetime, timezone

from flask import Blueprint, Response, current_app, request, session

from services.history_store import get_or_create_sid
from utils.csv_handler import results_to_csv_bytes, results_to_json_bytes
from utils.validators import (
    EmptyExportError,
    validate_export_format,
    validate_export_source,
)

export_bp = Blueprint("export", __name__)


@export_bp.get("/export/<fmt>")
def export(fmt):
    fmt = validate_export_format(fmt)
    source = validate_export_source(request.args.get("source"))

    store = current_app.extensions["history_store"]
    sid = get_or_create_sid(session)
    results = store.latest(sid)["results"] if source == "latest" else store.history(sid)
    if not results:
        raise EmptyExportError("There are no results to download yet. Analyze some reviews first.")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    filename = f"feedback-analysis-{source}-{stamp}.{fmt}"
    if fmt == "csv":
        body, mimetype = results_to_csv_bytes(results), "text/csv; charset=utf-8"
    else:
        models = current_app.extensions["feedback_service"].model_info
        body, mimetype = results_to_json_bytes(results, models), "application/json; charset=utf-8"

    return Response(
        body,
        mimetype=mimetype,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
