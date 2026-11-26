"""Sentiment: is the text positive, neutral or negative?

Model: cardiffnlp/twitter-roberta-base-sentiment-latest
  * Labels on its model card: Negative (0), Neutral (1), Positive (2). English only.
  * License: CC BY 4.0.
  * Trained on ~124M tweets, then fine-tuned on TweetEval. Short social-media
    style text is its home turf; long formal reviews can be less reliable.
"""
import re

from services.base_model import ModelError, TextClassifier

VALID_LABELS = ("negative", "neutral", "positive")

# Only used if a model exposes generic names such as LABEL_0 (the model card order).
_FALLBACK_BY_INDEX = {0: "negative", 1: "neutral", 2: "positive"}


def map_sentiment_label(raw_label, index):
    """Map a raw model label to 'negative' | 'neutral' | 'positive'."""
    label = str(raw_label).strip().lower()
    if label in VALID_LABELS:
        return label
    if re.fullmatch(r"label_\d+", label) and index in _FALLBACK_BY_INDEX:
        return _FALLBACK_BY_INDEX[index]
    raise ModelError(f"Unexpected sentiment label '{raw_label}' from the model.")


_USER_MENTION = re.compile(r"@\w+")
_URL = re.compile(r"https?://\S+")


def preprocess_for_twitter_roberta(text):
    """The model card asks to replace @mentions with '@user' and links with 'http'."""
    return _URL.sub("http", _USER_MENTION.sub("@user", text))


class SentimentService(TextClassifier):
    def map_label(self, raw_label, index):
        return map_sentiment_label(raw_label, index)

    def preprocess(self, texts):
        return [preprocess_for_twitter_roberta(t) for t in texts]

    def analyze(self, texts):
        return [
            {
                "sentiment": item["label"],
                "sentiment_confidence": item["confidence"],
                "sentiment_scores": item["scores"],
            }
            for item in self.classify(texts)
        ]
