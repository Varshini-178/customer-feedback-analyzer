"""Emotion: which specific feeling does the text express?

Model: bhadresh-savani/distilbert-base-uncased-emotion
  * Six labels on its model card: sadness, joy, love, anger, fear, surprise.
  * License: Apache-2.0. Trained on the dair-ai/emotion dataset (English tweets).
  * There is NO "neutral" label. A purely factual review still gets one of the
    six emotions, so look at the confidence value before trusting it.

Sentiment vs emotion: sentiment is the overall polarity (good / bad / neither).
Emotion is the specific feeling. "I am furious" and "I am heartbroken" are both
negative sentiment but different emotions (anger vs sadness).
"""
import re

from services.base_model import ModelError, TextClassifier
from utils.emoji_mapper import get_emoji, get_emotion_name

VALID_LABELS = ("sadness", "joy", "love", "anger", "fear", "surprise")

# Order used by the dair-ai/emotion training dataset. Only used if a model
# reports generic names (LABEL_0 ...).
_FALLBACK_BY_INDEX = dict(enumerate(VALID_LABELS))


def map_emotion_label(raw_label, index):
    label = str(raw_label).strip().lower()
    if label in VALID_LABELS:
        return label
    if re.fullmatch(r"label_\d+", label) and index in _FALLBACK_BY_INDEX:
        return _FALLBACK_BY_INDEX[index]
    raise ModelError(f"Unexpected emotion label '{raw_label}' from the model.")


class EmotionService(TextClassifier):
    def map_label(self, raw_label, index):
        return map_emotion_label(raw_label, index)

    def analyze(self, texts):
        return [
            {
                "emotion": item["label"],
                "emotion_name": get_emotion_name(item["label"]),
                "emoji": get_emoji(item["label"]),
                "emotion_confidence": item["confidence"],
                "emotion_scores": item["scores"],
            }
            for item in self.classify(texts)
        ]
