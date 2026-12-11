import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from banana_classifier import APPLE_MODEL_PATH, PREPROCESSING, extract_features, read_csv, sigmoid
from train import L2, Trial, fit, matrix, save_model


DATA_ROOT = Path(__file__).resolve().parents[2] / "output" / "apple_training"
CHANNELS = tuple(f"ch{i}_mv" for i in range(4))
FEATURES = tuple(
    f"ch{channel}_{feature}"
    for channel in range(4)
    for feature in ("filtered_peak_mv", "slope_mv_per_sample", "filtered_slope_mv_per_sample")
)
CHANNEL_WEIGHTS = (0.25, 0.25, 0.25, 0.25)
WITHIN_CHANNEL_WEIGHTS = (0.90, 0.05, 0.05)
BLEND = tuple(c * f for c in CHANNEL_WEIGHTS for f in WITHIN_CHANNEL_WEIGHTS)
SESSIONS = (("新鲜苹果_1", 0), ("氧化苹果_1", 1))


def load_records(root, settings):
    records = []
    for session, positive in SESSIONS:
        paths = sorted((root / session).glob("*.csv"), key=lambda path: int(path.stem))
        if len(paths) < 2:
            raise ValueError(f"{session}: at least two recordings are required")
        for index, path in enumerate(paths):
            _, features, _, _ = extract_features(read_csv(path, CHANNELS), settings)
            # The shared binary fitter uses 1 for the positive class, which is oxidation here.
            trial = Trial(session, session, positive, features)
            records.append({
                "file": path.relative_to(root).as_posix(),
                "sha256": sha256(path.read_bytes()).hexdigest(),
                "trial": trial,
                "fold": index * min(5, len(paths)) // len(paths),
            })
    return records


def validate_recordings(records):
    predictions = []
    for fold in sorted({record["fold"] for record in records}):
        training = [record["trial"] for record in records if record["fold"] != fold]
        held = [record for record in records if record["fold"] == fold]
        fitted = fit(training, FEATURES, BLEND)
        x = matrix([record["trial"] for record in held], FEATURES)
        logits = fitted["intercept"] + ((x - fitted["center"]) / fitted["scale"]) @ fitted["coefficient"]
        for record, logit in zip(held, logits):
            expected = "oxidized" if record["trial"].rotten else "fresh"
            predicted = "oxidized" if logit >= 0 else "fresh"
            predictions.append({
                "file": record["file"], "fold": fold + 1, "expected": expected,
                "predicted": predicted, "score": round(sigmoid(logit), 4),
            })
    counts = Counter((p["expected"], p["predicted"]) for p in predictions)
    return {
        "method": "five-fold blocked validation of repeated recordings",
        "independent_fruit_count": 2,
        "scope": "Each class contains repeated measurements of one apple.",
        "correct": sum(p["expected"] == p["predicted"] for p in predictions),
        "total": len(predictions),
        "counts": {
            "fresh_correct": counts["fresh", "fresh"],
            "fresh_as_oxidized": counts["fresh", "oxidized"],
            "oxidized_correct": counts["oxidized", "oxidized"],
            "oxidized_as_fresh": counts["oxidized", "fresh"],
        },
        "predictions": predictions,
    }


def main():
    parser = argparse.ArgumentParser(description="Train the four-channel fresh/oxidized apple model.")
    parser.add_argument("--data-root", type=Path, default=DATA_ROOT)
    parser.add_argument("--output", type=Path, default=APPLE_MODEL_PATH)
    args = parser.parse_args()

    settings = deepcopy(PREPROCESSING)
    # The recordings contain about ten seconds of empty chamber before insertion.
    settings["exposure_start_index"] = 10
    records = load_records(args.data_root, settings)
    fitted = fit([record["trial"] for record in records], FEATURES, BLEND)
    fitted["channel_weights"] = list(CHANNEL_WEIGHTS)
    fitted["within_channel_weights"] = list(WITHIN_CHANNEL_WEIGHTS)
    validation = validate_recordings(records)
    model = {
        "schema_version": 1,
        "fruit": "apple",
        "channel_count": 4,
        "positive_label": "oxidized",
        "negative_label": "fresh",
        "default_variant": "apple_four_channel",
        "preprocessing": settings,
        "grade_thresholds": {"fresh_below": 0.5, "suspect_at_or_above": 0.5},
        "grade_labels": {"fresh": "fresh", "normal": "uncertain", "suspect_rotten": "oxidized"},
        "l2": L2,
        "variants": {"apple_four_channel": fitted},
        "validation": validation,
        "training_sources": [{"file": r["file"], "sha256": r["sha256"]} for r in records],
    }
    save_model(model, args.output)
    print(json.dumps({k: v for k, v in validation.items() if k != "predictions"}, indent=2))


if __name__ == "__main__":
    main()
