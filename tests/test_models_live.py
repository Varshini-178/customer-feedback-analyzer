"""LIVE tests with the REAL pretrained models.

Skipped by default because they download ~1.5 GB on first run and are slow.
Run them on your machine after `python scripts/setup_models.py download`:

    Windows CMD:        set RUN_MODEL_TESTS=1 && pytest tests/test_models_live.py -v
    Windows PowerShell: $env:RUN_MODEL_TESTS="1"; pytest tests/test_models_live.py -v

The assertions are deliberately loose (clear-cut examples, valid label sets).
If one fails, look at the printed result before assuming a bug: it may be genuine
model behaviour (see "Model details and limitations" in the README).
"""
import os

import pytest

from config import Config
from services.feedback_service import FeedbackService

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_MODEL_TESTS") != "1",
    reason="Set RUN_MODEL_TESTS=1 to run tests that use the real models.",
)

POSITIVE = "I absolutely love this product. It works perfectly and arrived early!"
NEGATIVE = "Terrible quality. It broke after two days and support ignored me. Very disappointed."


@pytest.fixture(scope="module")
def results():
    service = FeedbackService.from_config(
        {
            "MAX_TOKENS": Config.MAX_TOKENS,
            "BATCH_SIZE": Config.BATCH_SIZE,
            "SENTIMENT_MODEL_ID": Config.SENTIMENT_MODEL_ID,
            "RATING_MODEL_ID": Config.RATING_MODEL_ID,
            "EMOTION_MODEL_ID": Config.EMOTION_MODEL_ID,
            "MODEL_MEMORY_MODE": "low",
        }
    )
    out = service.analyze_texts([POSITIVE, NEGATIVE])
    for item in out:
        print(item["review"], "->", item["sentiment"], item["rating"], item["emotion"])
    return out


def test_positive_review(results):
    r = results[0]
    assert r["sentiment"] == "positive"
    assert r["rating"] >= 4


def test_negative_review(results):
    r = results[1]
    assert r["sentiment"] == "negative"
    assert r["rating"] <= 2


def test_outputs_are_valid_and_consistent(results):
    for r in results:
        assert r["sentiment"] in {"negative", "neutral", "positive"}
        assert r["rating"] in {1, 2, 3, 4, 5}
        assert r["emotion"] in {"sadness", "joy", "love", "anger", "fear", "surprise"}
        assert r["emoji"] != "❔"
        for key in ("sentiment_confidence", "rating_confidence", "emotion_confidence"):
            assert 0.0 <= r[key] <= 1.0
        assert abs(sum(r["sentiment_scores"].values()) - 1.0) < 1e-3
        assert abs(sum(r["rating_scores"].values()) - 1.0) < 1e-3
        assert abs(sum(r["emotion_scores"].values()) - 1.0) < 1e-3


def test_batch_order_is_preserved_with_different_lengths():
    service = FeedbackService.from_config(
        {
            "MAX_TOKENS": Config.MAX_TOKENS,
            "BATCH_SIZE": 2,
            "SENTIMENT_MODEL_ID": Config.SENTIMENT_MODEL_ID,
            "RATING_MODEL_ID": Config.RATING_MODEL_ID,
            "EMOTION_MODEL_ID": Config.EMOTION_MODEL_ID,
            "MODEL_MEMORY_MODE": "low",
        }
    )
    texts = [NEGATIVE, "Great!", POSITIVE + " " + POSITIVE, "Terrible."]
    alone = [service.analyze_texts([t])[0] for t in texts]
    together = service.analyze_texts(texts)
    # Batching and length-sorting must not change any prediction.
    assert [r["sentiment"] for r in together] == [r["sentiment"] for r in alone]
    assert [r["rating"] for r in together] == [r["rating"] for r in alone]
    assert [r["emotion"] for r in together] == [r["emotion"] for r in alone]
