"""Shared code for the three Hugging Face classifiers.

Why a base class? Sentiment, rating and emotion models all work the same way
(tokenize -> run the network -> softmax -> pick the best label). Only the
LABEL MAPPING differs, so each service subclass just implements `map_label`.

PyTorch and Transformers are imported lazily (inside `load`), so the web app
starts instantly and the tests run even on a machine without PyTorch.
"""
import gc
import logging

logger = logging.getLogger(__name__)


class ModelError(Exception):
    """A model could not be loaded or run. The message is safe to show to users."""


class TextClassifier:
    def __init__(self, model_id, max_tokens=384, batch_size=8):
        self.model_id = model_id
        self.max_tokens = max_tokens
        self.batch_size = batch_size
        self._tokenizer = None
        self._model = None
        self._labels = None

    # ----- label handling (overridden by subclasses) -------------------
    def map_label(self, raw_label, index):
        """Turn the model's own label (e.g. 'LABEL_2' or '5 stars') into our label."""
        raise NotImplementedError

    def preprocess(self, texts):
        """Optional text clean-up required by a model card. Default: no change."""
        return texts

    def _normalize_labels(self, id2label):
        """Build our label list, in the model's output order, and fail loudly if unexpected."""
        raw = [id2label[i] for i in range(len(id2label))]
        return [self.map_label(label, i) for i, label in enumerate(raw)], raw

    # ----- lifecycle ----------------------------------------------------
    @property
    def is_loaded(self):
        return self._model is not None

    @property
    def labels(self):
        if self._labels is None:
            raise ModelError("The model is not loaded yet.")
        return self._labels

    def inspect_labels(self):
        """Read ONLY the small config file (no weights) and return [(index, raw, mapped)]."""
        try:
            from transformers import AutoConfig

            config = AutoConfig.from_pretrained(self.model_id)
        except ImportError as exc:
            raise ModelError(
                "PyTorch/Transformers are not installed. Run: pip install -r requirements.txt"
            ) from exc
        except Exception as exc:
            logger.exception("Could not read config for %s", self.model_id)
            raise ModelError(self._load_hint()) from exc
        mapped, raw = self._normalize_labels(config.id2label)
        return [(i, raw[i], mapped[i]) for i in range(len(raw))]

    def load(self):
        """Load tokenizer and weights into memory (no-op if already loaded)."""
        if self.is_loaded:
            return
        try:
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            tokenizer = AutoTokenizer.from_pretrained(self.model_id)
            model = AutoModelForSequenceClassification.from_pretrained(self.model_id)
            model.eval()  # inference mode: switches off training-only behaviour
        except ImportError as exc:
            raise ModelError(
                "PyTorch/Transformers are not installed. Run: pip install -r requirements.txt"
            ) from exc
        except MemoryError as exc:
            raise ModelError(
                "Not enough free memory to load the model. Close other programs "
                "and make sure MODEL_MEMORY_MODE=low."
            ) from exc
        except Exception as exc:
            logger.exception("Could not load model %s", self.model_id)
            raise ModelError(self._load_hint()) from exc

        labels, _raw = self._normalize_labels(model.config.id2label)
        self._tokenizer, self._model, self._labels = tokenizer, model, labels
        logger.info("Loaded model %s with labels %s", self.model_id, labels)

    def unload(self):
        """Release the model so another one can use the memory."""
        self._tokenizer = None
        self._model = None
        self._labels = None
        gc.collect()

    def _load_hint(self):
        return (
            f"The model '{self.model_id}' could not be loaded. If this is the first run, "
            "check your internet connection and free disk space, then run "
            "'python scripts/setup_models.py download'."
        )

    # ----- inference ----------------------------------------------------
    def predict_proba(self, texts):
        """Return one list of class probabilities per text (same order as `texts`).

        Efficiency without changing the result: texts are processed in small
        batches, sorted by length so short reviews are not padded to the length of
        a long one. Each review is still scored on its own text only, so sorting
        and batching do not change any prediction.
        """
        if not self.is_loaded:
            raise ModelError("The model is not loaded yet.")
        try:
            import torch

            order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
            out = [None] * len(texts)
            with torch.inference_mode():  # no gradients: less memory, faster
                for start in range(0, len(order), self.batch_size):
                    idx = order[start : start + self.batch_size]
                    batch = [texts[i] for i in idx]
                    encoded = self._tokenizer(
                        batch,
                        padding=True,
                        truncation=True,   # long text is cut at max_tokens
                        max_length=self.max_tokens,
                        return_tensors="pt",
                    )
                    logits = self._model(**encoded).logits
                    probs = torch.softmax(logits, dim=-1).tolist()
                    for i, p in zip(idx, probs):
                        out[i] = p
            return out
        except ModelError:
            raise
        except Exception as exc:
            logger.exception("Inference failed for %s", self.model_id)
            raise ModelError(
                "The model failed while analyzing the text. Please try again with fewer reviews."
            ) from exc

    def classify(self, texts):
        """Return [{'label', 'confidence', 'scores'}] for each text.

        `confidence` is the softmax probability of the chosen label. It says how
        strongly the model prefers that label, NOT how likely the label is to be right.
        """
        probs = self.predict_proba(self.preprocess(texts))
        labels = self.labels
        results = []
        for row in probs:
            best = max(range(len(row)), key=row.__getitem__)
            results.append(
                {
                    "label": labels[best],
                    "confidence": float(row[best]),
                    "scores": {labels[i]: float(p) for i, p in enumerate(row)},
                }
            )
        return results
