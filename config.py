"""Central configuration for the Customer Feedback Analyzer.

Every setting can be overridden with an environment variable (or a line in a
local `.env` file, which is NOT committed to Git). Invalid values fall back to
the safe defaults below instead of crashing the app.
"""
import os
import secrets

from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# Read the optional .env file BEFORE anything else looks at os.environ.
load_dotenv(os.path.join(BASE_DIR, ".env"))

# Quieter, safer defaults for Hugging Face libraries on a Windows laptop.
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


def _int_env(name, default, minimum=1, maximum=None):
    """Read an integer environment variable, falling back to `default`."""
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    if value < minimum or (maximum is not None and value > maximum):
        return default
    return value


def _choice_env(name, default, choices):
    raw = (os.environ.get(name) or "").strip().lower()
    return raw if raw in choices else default


def _bool_env(name, default=False):
    raw = (os.environ.get(name) or "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


class Config:
    # --- Security -------------------------------------------------------
    # If SECRET_KEY is not set we generate a random one for this run only.
    # That is fine locally (sessions and history reset on restart anyway),
    # but a real deployment must set SECRET_KEY explicitly.
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    SECRET_KEY_FROM_ENV = bool(os.environ.get("SECRET_KEY"))
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _bool_env("SESSION_COOKIE_SECURE", False)
    CSRF_ENABLED = True

    # --- Limits (documented in README) ---------------------------------
    MAX_REVIEW_CHARS = _int_env("MAX_REVIEW_CHARS", 1000)
    MAX_UPLOAD_MB = _int_env("MAX_UPLOAD_MB", 2)
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024  # Flask rejects bigger requests (HTTP 413)
    MAX_CSV_ROWS = _int_env("MAX_CSV_ROWS", 500)
    DEFAULT_CSV_COLUMN = "feedback"

    # --- In-memory history ---------------------------------------------
    HISTORY_LIMIT = _int_env("HISTORY_LIMIT", 50)
    MAX_SESSIONS = _int_env("MAX_SESSIONS", 200)  # how many visitors' histories we keep in RAM

    # --- Models ----------------------------------------------------------
    SENTIMENT_MODEL_ID = os.environ.get(
        "SENTIMENT_MODEL_ID", "cardiffnlp/twitter-roberta-base-sentiment-latest"
    )
    RATING_MODEL_ID = os.environ.get(
        "RATING_MODEL_ID", "nlptown/bert-base-multilingual-uncased-sentiment"
    )
    EMOTION_MODEL_ID = os.environ.get(
        "EMOTION_MODEL_ID", "bhadresh-savani/distilbert-base-uncased-emotion"
    )
    # "low"  = load one model at a time and free it afterwards (least RAM, slower per click)
    # "keep" = keep all three loaded after first use (faster, needs roughly 2 GB free RAM)
    MODEL_MEMORY_MODE = _choice_env("MODEL_MEMORY_MODE", "low", {"low", "keep"})
    BATCH_SIZE = _int_env("BATCH_SIZE", 8, maximum=64)
    MAX_TOKENS = _int_env("MAX_TOKENS", 384, minimum=16, maximum=512)

    # --- Paths -----------------------------------------------------------
    SAMPLE_DATA_DIR = os.path.join(BASE_DIR, "sample_data")
