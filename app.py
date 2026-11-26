"""Application entry point.

Run locally with:   python app.py
Then open:          http://127.0.0.1:5000
"""
import logging
import os

from flask import Flask, render_template
from werkzeug.exceptions import HTTPException

from config import Config
from routes import register_blueprints
from services.base_model import ModelError
from services.feedback_service import FeedbackService
from services.history_store import HistoryStore
from utils.security import init_security
from utils.validators import ValidationError

logger = logging.getLogger(__name__)


def create_app(config_overrides=None, feedback_service=None):
    """Build the Flask app.

    `config_overrides` and `feedback_service` exist so tests can plug in a
    different configuration or a stand-in service. In normal use leave both empty.
    """
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)
        # Keep MAX_CONTENT_LENGTH consistent if a test changes the MB limit.
        if "MAX_UPLOAD_MB" in config_overrides and "MAX_CONTENT_LENGTH" not in config_overrides:
            app.config["MAX_CONTENT_LENGTH"] = app.config["MAX_UPLOAD_MB"] * 1024 * 1024

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if not app.config.get("SECRET_KEY_FROM_ENV") and not app.testing:
        logger.warning(
            "SECRET_KEY is not set: using a random key for this run. Set SECRET_KEY in .env "
            "for anything beyond local testing."
        )

    # Models are NOT loaded here. They load on first use, so startup is instant.
    app.extensions["feedback_service"] = feedback_service or FeedbackService.from_config(app.config)
    app.extensions["history_store"] = HistoryStore(
        history_limit=app.config["HISTORY_LIMIT"], max_sessions=app.config["MAX_SESSIONS"]
    )

    init_security(app)
    register_blueprints(app)
    _register_error_handlers(app)

    @app.context_processor
    def inject_globals():
        return {
            "limits": {
                "max_chars": app.config["MAX_REVIEW_CHARS"],
                "max_mb": app.config["MAX_UPLOAD_MB"],
                "max_rows": app.config["MAX_CSV_ROWS"],
                "history": app.config["HISTORY_LIMIT"],
                "default_column": app.config["DEFAULT_CSV_COLUMN"],
            },
            "models": app.extensions["feedback_service"].model_info,
        }

    return app


def _register_error_handlers(app):
    def show(status, title, message):
        return render_template("error.html", status=status, title=title, message=message), status

    @app.errorhandler(ValidationError)
    def handle_validation(error):
        return show(error.status_code, "Please check your input", error.message)

    @app.errorhandler(ModelError)
    def handle_model(error):
        return show(503, "The analysis models are unavailable", str(error))

    @app.errorhandler(HTTPException)
    def handle_http(error):
        if error.code == 413:
            message = f"The upload is too large. The maximum file size is {app.config['MAX_UPLOAD_MB']} MB."
        else:
            message = error.description
        return show(error.code, error.name, message)

    @app.errorhandler(Exception)
    def handle_unexpected(error):
        # Full details go to the terminal log only; the user sees a generic message.
        logger.exception("Unhandled error")
        return show(500, "Something went wrong", "An unexpected error occurred. Please try again.")


app = create_app()

if __name__ == "__main__":
    # debug stays OFF: Flask's debugger lets anyone who can reach the page run code.
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=False,
    )
