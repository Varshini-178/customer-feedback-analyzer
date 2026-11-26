"""Check, download and try the three models, ONE AT A TIME (low memory use).

Run from the project folder, with your virtual environment active:

    python scripts/setup_models.py sizes      # ask Hugging Face how big the files are (downloads nothing)
    python scripts/setup_models.py download   # download each model and verify its labels
    python scripts/setup_models.py demo       # run sample reviews through the real models
"""
import argparse
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from config import Config  # noqa: E402  (must come after sys.path change)
from services.base_model import ModelError  # noqa: E402
from services.feedback_service import FeedbackService  # noqa: E402

SAMPLE_REVIEWS = [
    "I absolutely love this product. It works perfectly and arrived early!",
    "Terrible quality. It broke after two days and support ignored me.",
    "It is okay. Does the job, nothing special.",
    "I am so scared this will break again, it overheated last night.",
]


def _config_dict():
    return {
        "MAX_TOKENS": Config.MAX_TOKENS,
        "BATCH_SIZE": Config.BATCH_SIZE,
        "SENTIMENT_MODEL_ID": Config.SENTIMENT_MODEL_ID,
        "RATING_MODEL_ID": Config.RATING_MODEL_ID,
        "EMOTION_MODEL_ID": Config.EMOTION_MODEL_ID,
        "MODEL_MEMORY_MODE": "low",
    }


def _mb(num_bytes):
    return f"{num_bytes / 1024 / 1024:,.0f} MB"


def cmd_sizes():
    from huggingface_hub import HfApi

    api = HfApi()
    grand_total = 0
    for model_id in (Config.SENTIMENT_MODEL_ID, Config.RATING_MODEL_ID, Config.EMOTION_MODEL_ID):
        print(f"\n{model_id}")
        try:
            info = api.model_info(model_id, files_metadata=True)
        except Exception as exc:  # network problems, typos in the id, etc.
            print(f"  Could not reach Hugging Face: {exc}")
            continue
        files = {s.rfilename: (s.size or 0) for s in info.siblings}
        weights = [n for n in ("model.safetensors", "pytorch_model.bin") if n in files]
        weight_file = weights[0] if weights else None
        small = {n: s for n, s in files.items() if n.endswith((".json", ".txt")) and "/" not in n}
        total = (files[weight_file] if weight_file else 0) + sum(small.values())
        grand_total += total
        if weight_file:
            print(f"  weights ({weight_file}): {_mb(files[weight_file])}")
        print(f"  tokenizer/config files: {_mb(sum(small.values()))}")
        print(f"  ~ download size: {_mb(total)}")
    print(f"\nApproximate total download: {_mb(grand_total)} (stored in your Hugging Face cache)")
    print("Cache folder: set the HF_HOME environment variable to move it to another drive.")


def cmd_download():
    service = FeedbackService.from_config(_config_dict())
    for name, model in (("sentiment", service.sentiment), ("rating", service.rating), ("emotion", service.emotion)):
        print(f"\n[{name}] {model.model_id}")
        try:
            started = time.time()
            for index, raw, mapped in model.inspect_labels():
                print(f"  output {index}: model label {raw!r}  ->  app label {mapped!r}")
            model.load()  # downloads on first run, reads from cache afterwards
            print(f"  loaded OK in {time.time() - started:.1f} s")
        except ModelError as exc:
            print(f"  FAILED: {exc}")
            sys.exit(1)
        finally:
            model.unload()  # free memory before the next model
    print("\nAll three models are downloaded and their labels were mapped successfully.")


def cmd_demo():
    service = FeedbackService.from_config(_config_dict())
    started = time.time()
    results = service.analyze_texts(SAMPLE_REVIEWS)
    print(f"\nAnalyzed {len(results)} reviews in {time.time() - started:.1f} s\n")
    for r in results:
        print(f"Review   : {r['review']}")
        print(f"Sentiment: {r['sentiment']} ({r['sentiment_confidence']:.2f})")
        print(f"Rating   : {r['rating']} stars ({r['rating_confidence']:.2f})")
        print(f"Emotion  : {r['emotion']} {r['emoji']} ({r['emotion_confidence']:.2f})\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["sizes", "download", "demo"])
    args = parser.parse_args()
    try:
        {"sizes": cmd_sizes, "download": cmd_download, "demo": cmd_demo}[args.command]()
    except ModelError as exc:
        print(f"\nERROR: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
