"""Star rating: how many stars (1-5) would a review like this probably get?

Model: nlptown/bert-base-multilingual-uncased-sentiment
  * Predicts a 1-5 star rating for PRODUCT REVIEWS in English, Dutch, German,
    French, Italian and Spanish. License: MIT.
  * Its model card reports about 67% exact-match accuracy on English reviews and
    about 95% within one star. So an exact star count is an estimate.
  * It has five output classes, one per star count. This is a different task
    from the 3-class sentiment model above, so the two can disagree.
"""
import re

from services.base_model import ModelError, TextClassifier


def parse_star_label(raw_label, index):
    """Map '1 star' ... '5 stars' (or LABEL_0..LABEL_4) to the integer 1..5."""
    label = str(raw_label).strip().lower()
    match = re.match(r"^([1-5])\s*star", label)
    if match:
        return int(match.group(1))
    match = re.fullmatch(r"label_(\d+)", label)
    if match and 0 <= int(match.group(1)) <= 4:
        return int(match.group(1)) + 1  # LABEL_0 is the lowest class = 1 star
    raise ModelError(f"Unexpected star-rating label '{raw_label}' from the model.")


class RatingService(TextClassifier):
    def map_label(self, raw_label, index):
        return parse_star_label(raw_label, index)

    def analyze(self, texts):
        return [
            {
                "rating": item["label"],  # already an int from parse_star_label
                "rating_confidence": item["confidence"],
                "rating_scores": {str(k): v for k, v in item["scores"].items()},
            }
            for item in self.classify(texts)
        ]
