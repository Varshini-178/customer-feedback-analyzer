"""Shared test fixtures.

IMPORTANT: FakeFeedbackService below is a TEST STAND-IN used only so that the
route tests run in a second without downloading 1+ GB of models. It is never used
by the real app. Real model behaviour is checked separately by
tests/test_models_live.py (run it with RUN_MODEL_TESTS=1).
"""
import pytest

from app import create_app

TOKEN = "test-token"


def make_result(text):
    lowered = text.lower()
    if "love" in lowered or "great" in lowered:
        sentiment, rating, emotion, emoji = "positive", 5, "joy", "😄"
    elif "terrible" in lowered or "broke" in lowered:
        sentiment, rating, emotion, emoji = "negative", 1, "anger", "😠"
    else:
        sentiment, rating, emotion, emoji = "neutral", 3, "surprise", "😲"
    return {
        "review": text,
        "sentiment": sentiment,
        "sentiment_confidence": 0.9,
        "sentiment_scores": {sentiment: 0.9},
        "rating": rating,
        "rating_confidence": 0.8,
        "rating_scores": {str(rating): 0.8},
        "emotion": emotion,
        "emotion_name": emotion.capitalize(),
        "emoji": emoji,
        "emotion_confidence": 0.7,
        "emotion_scores": {emotion: 0.7},
        "analyzed_at": "2026-01-01T10:00:00Z",
    }


class FakeFeedbackService:
    model_info = {"sentiment": "test-sentiment", "rating": "test-rating", "emotion": "test-emotion"}

    def __init__(self, error=None):
        self.error = error
        self.calls = []

    def analyze_texts(self, texts):
        if self.error:
            raise self.error
        self.calls.append(list(texts))
        return [make_result(t) for t in texts]


@pytest.fixture
def fake_service():
    return FakeFeedbackService()


@pytest.fixture
def app(fake_service):
    return create_app(
        {"TESTING": True, "SECRET_KEY": "test-secret", "MAX_UPLOAD_MB": 1},
        feedback_service=fake_service,
    )


@pytest.fixture
def client(app):
    client = app.test_client()
    with client.session_transaction() as session:
        session["csrf"] = TOKEN  # lets tests submit forms like a real browser would
    return client


def post(client, url, data=None, **kwargs):
    """POST helper that adds the CSRF token."""
    payload = dict(data or {})
    payload["csrf_token"] = TOKEN
    return client.post(url, data=payload, **kwargs)
