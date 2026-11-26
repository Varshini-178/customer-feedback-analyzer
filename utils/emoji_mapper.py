"""Emotion label -> emoji and readable name.

Only the six labels that the DistilBERT emotion model really outputs are
listed. If a different emotion model is configured later, add its labels here.
"""

EMOTION_EMOJI = {
    "joy": "😄",
    "love": "🥰",
    "surprise": "😲",
    "anger": "😠",
    "fear": "😨",
    "sadness": "😢",
}

EMOTION_DISPLAY_NAMES = {
    "joy": "Joy",
    "love": "Love",
    "surprise": "Surprise",
    "anger": "Anger",
    "fear": "Fear",
    "sadness": "Sadness",
}

UNKNOWN_EMOJI = "❔"


def get_emoji(emotion_label):
    """Return the emoji for an emotion label (case-insensitive)."""
    return EMOTION_EMOJI.get(str(emotion_label).strip().lower(), UNKNOWN_EMOJI)


def get_emotion_name(emotion_label):
    """Return a readable name such as 'Joy'. Unknown labels are capitalised as-is."""
    key = str(emotion_label).strip().lower()
    return EMOTION_DISPLAY_NAMES.get(key, key.capitalize())
