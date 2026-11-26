"""Tests for the service logic that does NOT need the real models:
label mapping, emoji mapping, classification maths, memory strategy and history.

These tests use tiny stand-in classes. They check OUR code (mapping, ordering,
loading/unloading). They say nothing about model accuracy; for that see
tests/test_models_live.py.
"""
import pytest

from services.base_model import ModelError, TextClassifier
from services.emotion_service import map_emotion_label
from services.feedback_service import FeedbackService, build_explanation
from services.history_store import HistoryStore
from services.rating_service import parse_star_label
from services.sentiment_service import map_sentiment_label, preprocess_for_twitter_roberta
from tests.conftest import make_result
from utils.emoji_mapper import EMOTION_EMOJI, get_emoji, get_emotion_name


# ---------- label mapping ----------

@pytest.mark.parametrize("raw,expected", [("negative", "negative"), ("Neutral", "neutral"), ("POSITIVE", "positive")])
def test_sentiment_labels(raw, expected):
    assert map_sentiment_label(raw, 0) == expected


def test_sentiment_generic_labels_follow_model_card_order():
    assert [map_sentiment_label(f"LABEL_{i}", i) for i in range(3)] == ["negative", "neutral", "positive"]


def test_unknown_sentiment_label_fails_loudly():
    with pytest.raises(ModelError):
        map_sentiment_label("happy", 0)


@pytest.mark.parametrize("raw,stars", [("1 star", 1), ("2 stars", 2), ("5 stars", 5), ("LABEL_0", 1), ("LABEL_4", 5)])
def test_star_labels(raw, stars):
    assert parse_star_label(raw, 0) == stars


@pytest.mark.parametrize("raw", ["6 stars", "0 stars", "LABEL_5", "great"])
def test_bad_star_labels(raw):
    with pytest.raises(ModelError):
        parse_star_label(raw, 0)


def test_emotion_labels():
    assert map_emotion_label("Joy", 1) == "joy"
    assert [map_emotion_label(f"LABEL_{i}", i) for i in range(6)] == [
        "sadness", "joy", "love", "anger", "fear", "surprise",
    ]
    with pytest.raises(ModelError):
        map_emotion_label("neutral", 0)


def test_emoji_mapper():
    assert set(EMOTION_EMOJI) == {"joy", "love", "surprise", "anger", "fear", "sadness"}
    assert get_emoji("JOY") == EMOTION_EMOJI["joy"]
    assert get_emoji("not-an-emotion") == "❔"
    assert get_emotion_name("sadness") == "Sadness"


def test_twitter_preprocessing_follows_model_card():
    assert preprocess_for_twitter_roberta("Thanks @bob see https://x.co/a") == "Thanks @user see http"


# ---------- classification maths (no real model) ----------

class _FixedClassifier(TextClassifier):
    """TextClassifier whose probabilities are fixed, to test argmax/label logic."""

    def __init__(self, probs, labels):
        super().__init__("fixed")
        self._probs, self._labels = probs, labels
        self._model = object()  # pretend loaded

    def predict_proba(self, texts):
        return self._probs[: len(texts)]


def test_classify_picks_highest_probability_label():
    clf = _FixedClassifier([[0.1, 0.2, 0.7], [0.6, 0.3, 0.1]], ["negative", "neutral", "positive"])
    out = clf.classify(["a", "b"])
    assert [o["label"] for o in out] == ["positive", "negative"]
    assert out[0]["confidence"] == pytest.approx(0.7)
    assert out[1]["scores"]["neutral"] == pytest.approx(0.3)


def test_predict_proba_requires_loaded_model():
    with pytest.raises(ModelError):
        TextClassifier("x").predict_proba(["a"])


def test_load_without_torch_gives_friendly_error_or_loads(monkeypatch):
    """If PyTorch/Transformers are missing, the user gets a clear ModelError, not an ImportError."""
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401
        pytest.skip("PyTorch and Transformers are installed here; nothing to simulate")
    except ImportError:
        pass
    with pytest.raises(ModelError) as info:
        TextClassifier("some/model").load()
    assert "pip install" in str(info.value)


# ---------- memory strategy ----------

class _Recorder:
    """Stand-in model service that records load/unload calls and how many are loaded at once."""

    peak_loaded = 0
    currently_loaded = 0
    events = []

    def __init__(self, name):
        self.name = name
        self.model_id = name
        self.loaded = False

    def load(self):
        if not self.loaded:
            self.loaded = True
            _Recorder.currently_loaded += 1
            _Recorder.peak_loaded = max(_Recorder.peak_loaded, _Recorder.currently_loaded)
            _Recorder.events.append(f"load:{self.name}")

    def unload(self):
        if self.loaded:
            self.loaded = False
            _Recorder.currently_loaded -= 1
            _Recorder.events.append(f"unload:{self.name}")

    def analyze(self, texts):
        assert self.loaded
        base = make_result("x")
        keys = {
            "sentiment": ["sentiment", "sentiment_confidence", "sentiment_scores"],
            "rating": ["rating", "rating_confidence", "rating_scores"],
            "emotion": ["emotion", "emotion_name", "emoji", "emotion_confidence", "emotion_scores"],
        }[self.name]
        return [{k: base[k] for k in keys} for _ in texts]


@pytest.fixture
def recorders():
    _Recorder.peak_loaded, _Recorder.currently_loaded, _Recorder.events = 0, 0, []
    return _Recorder("sentiment"), _Recorder("rating"), _Recorder("emotion")


def test_low_memory_mode_never_holds_two_models(recorders):
    svc = FeedbackService(*recorders, memory_mode="low")
    results = svc.analyze_texts(["one", "two"])
    assert len(results) == 2
    assert _Recorder.peak_loaded == 1
    assert _Recorder.events == [
        "load:sentiment", "unload:sentiment",
        "load:rating", "unload:rating",
        "load:emotion", "unload:emotion",
    ]


def test_low_memory_mode_unloads_even_when_a_model_fails(recorders):
    sentiment, rating, emotion = recorders

    def boom(texts):
        raise ModelError("boom")

    rating.analyze = boom
    svc = FeedbackService(sentiment, rating, emotion, memory_mode="low")
    with pytest.raises(ModelError):
        svc.analyze_texts(["one"])
    assert _Recorder.currently_loaded == 0


def test_keep_mode_keeps_models_loaded(recorders):
    svc = FeedbackService(*recorders, memory_mode="keep")
    svc.analyze_texts(["one"])
    assert _Recorder.currently_loaded == 3
    svc.analyze_texts(["two"])
    assert _Recorder.events.count("load:sentiment") == 1  # not reloaded


def test_empty_input_does_not_load_models(recorders):
    assert FeedbackService(*recorders).analyze_texts([]) == []
    assert _Recorder.events == []


def test_results_keep_original_text_and_order(recorders):
    results = FeedbackService(*recorders).analyze_texts(["first", "second", "third"])
    assert [r["review"] for r in results] == ["first", "second", "third"]
    assert all(r["analyzed_at"].endswith("Z") for r in results)


# ---------- explanation ----------

def test_explanation_is_cautious_and_flags_disagreement():
    result = make_result("I love it")
    text = build_explanation(result)
    assert "not certain knowledge" in text
    assert "disagree" not in text

    result["sentiment"], result["rating"] = "positive", 1
    assert "disagree" in build_explanation(result)
    assert "1 star," in build_explanation(result)


# ---------- history ----------

def test_history_limit_and_order():
    store = HistoryStore(history_limit=3)
    for word in ["a1", "b2", "c3", "d4"]:
        store.add_results("sid", [make_result(word)], source="single")
    assert [r["review"] for r in store.history("sid")] == ["d4", "c3", "b2"]
    assert store.stats("sid")["total"] == 4  # lifetime counter is not capped by the feed size


def test_history_is_separate_per_visitor_and_clearable():
    store = HistoryStore()
    store.add_results("a", [make_result("love")], source="single")
    assert store.history("b") == []
    store.clear("a")
    assert store.history("a") == [] and store.stats("a")["total"] == 0


def test_history_bounded_number_of_visitors():
    store = HistoryStore(max_sessions=2)
    for sid in ("a", "b", "c"):
        store.add_results(sid, [make_result("love")], source="single")
    assert store.history("a") == []  # oldest visitor was forgotten
    assert len(store.history("c")) == 1


def test_stats_counts_and_average():
    store = HistoryStore()
    store.add_results("s", [make_result("love"), make_result("terrible")], source="bulk")
    stats = store.stats("s")
    assert stats["sentiment"] == {"positive": 1, "neutral": 0, "negative": 1}
    assert stats["average_rating"] == 3.0
