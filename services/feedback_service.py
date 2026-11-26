"""Combines the three models into one result per review.

Memory strategy (important on an 8 GB laptop)
---------------------------------------------
MODEL_MEMORY_MODE=low   (default)
    For each request we load model 1, run ALL the texts through it, free it,
    then do the same for model 2 and model 3. Only ONE model is ever in RAM.
    A single review is slower (models are re-read from disk each time) but safe.
MODEL_MEMORY_MODE=keep
    Models stay in memory after first use. Faster, but needs about 2 GB free RAM.
"""
import threading
from datetime import datetime, timezone

from services.base_model import ModelError
from services.emotion_service import EmotionService
from services.rating_service import RatingService
from services.sentiment_service import SentimentService


def build_explanation(result):
    """Plain-English summary of one result. Deliberately cautious in tone."""
    stars = result["rating"]
    star_word = "star" if stars == 1 else "stars"
    text = (
        f"The sentiment model leans {result['sentiment']}, the rating model estimates about "
        f"{stars} {star_word}, and the emotion model picks '{result['emotion_name']}'. "
        "These are statistical guesses from pretrained models, not certain knowledge of "
        "how the customer actually feels."
    )
    sentiment = result["sentiment"]
    if (sentiment == "positive" and stars <= 2) or (sentiment == "negative" and stars >= 4):
        text += (
            " The sentiment and rating models disagree here. That can happen because they "
            "were trained on different data (tweets vs product reviews) and answer different "
            "questions, so read the review yourself before drawing conclusions."
        )
    return text


class FeedbackService:
    def __init__(self, sentiment, rating, emotion, memory_mode="low"):
        self.sentiment = sentiment
        self.rating = rating
        self.emotion = emotion
        self.memory_mode = memory_mode
        # Only one analysis at a time: two simultaneous requests would otherwise
        # load models twice and could exhaust RAM on a small laptop.
        self._lock = threading.Lock()

    @classmethod
    def from_config(cls, config):
        kwargs = {"max_tokens": config["MAX_TOKENS"], "batch_size": config["BATCH_SIZE"]}
        return cls(
            SentimentService(config["SENTIMENT_MODEL_ID"], **kwargs),
            RatingService(config["RATING_MODEL_ID"], **kwargs),
            EmotionService(config["EMOTION_MODEL_ID"], **kwargs),
            memory_mode=config["MODEL_MEMORY_MODE"],
        )

    @property
    def model_info(self):
        return {
            "sentiment": self.sentiment.model_id,
            "rating": self.rating.model_id,
            "emotion": self.emotion.model_id,
        }

    def _run_stage(self, service, texts):
        try:
            service.load()
            return service.analyze(texts)
        finally:
            if self.memory_mode == "low":
                service.unload()

    def analyze_texts(self, texts):
        """Run all three models over `texts` (already validated) and return result dicts."""
        if not texts:
            return []
        with self._lock:
            sentiments = self._run_stage(self.sentiment, texts)
            ratings = self._run_stage(self.rating, texts)
            emotions = self._run_stage(self.emotion, texts)

        analyzed_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        results = []
        for text, s, r, e in zip(texts, sentiments, ratings, emotions):
            results.append({"review": text, **s, **r, **e, "analyzed_at": analyzed_at})
        return results


__all__ = ["FeedbackService", "ModelError", "build_explanation"]
