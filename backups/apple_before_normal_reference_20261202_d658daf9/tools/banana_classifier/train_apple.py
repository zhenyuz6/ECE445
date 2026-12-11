import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from banana_classifier import APPLE_MODEL_PATH, extract_features, predict, read_csv, sigmoid
from train import BANANA_PREPROCESSING, L2, Trial, fit, matrix, save_model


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
                "label_basis": "legacy_operator_label",
                "annotation": None,
            })

    manifest = root / "annotations.json"
    if manifest.exists():
        annotations = json.loads(manifest.read_text(encoding="utf-8-sig"))
        if annotations.get("schema_version") != 1:
            raise ValueError("unsupported apple annotation schema")
        known = {record["file"] for record in records}
        for session in annotations["sessions"]:
            label = session["label"]
            if label not in ("fresh", "oxidized", "suspected_oxidized"):
                raise ValueError(f"unknown apple training label: {label}")
            directory = (root / session["directory"]).resolve()
            if not directory.is_relative_to(root.resolve()):
                raise ValueError("annotation directory is outside the training root")
            for entry in session["recordings"]:
                path = (directory / entry["file"]).resolve()
                if not path.is_relative_to(directory):
                    raise ValueError("annotation recording is outside its session")
                relative = path.relative_to(root.resolve()).as_posix()
                if relative in known:
                    raise ValueError(f"duplicate annotated recording: {relative}")
                known.add(relative)
                digest = sha256(path.read_bytes()).hexdigest()
                if entry.get("sha256", digest) != digest:
                    raise ValueError(f"annotated recording hash mismatch: {relative}")
                _, features, _, _ = extract_features(read_csv(path, CHANNELS), settings)
                trial = Trial(session["group"], session["directory"], int(label != "fresh"), features)
                records.append({
                    "file": relative,
                    "sha256": digest,
                    "trial": trial,
                    "fold": None,
                    "label_basis": session["label_basis"],
                    "annotation": {k: v for k, v in session.items() if k != "recordings"},
                    "source": entry.get("source"),
                })
    return records


def validate_recordings(records):
    predictions = []
    for fold in sorted({record["fold"] for record in records if record["fold"] is not None}):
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
    added_holdouts = []
    for group in sorted({r["trial"].group for r in records if r["annotation"] is not None}):
        training = [r["trial"] for r in records if r["trial"].group != group]
        held = [r for r in records if r["trial"].group == group]
        fitted = fit(training, FEATURES, BLEND)
        x = matrix([r["trial"] for r in held], FEATURES)
        logits = fitted["intercept"] + ((x - fitted["center"]) / fitted["scale"]) @ fitted["coefficient"]
        for record, logit in zip(held, logits):
            added_holdouts.append({
                "file": record["file"], "group": group,
                "expected": "oxidized" if record["trial"].rotten else "fresh",
                "predicted": "oxidized" if logit >= 0 else "fresh", "score": round(sigmoid(logit), 4),
            })
    return {
        "method": "five-fold blocked validation of legacy recordings, using annotated sessions as training augmentation",
        "independent_fruit_count": None if any(r["annotation"] is not None for r in records) else 2,
        "confirmed_legacy_independent_fruit_count": 2,
        "scope": "Legacy recordings come from one apple per class. Added session specimen identities are unconfirmed. Added sessions are evaluated separately as whole-session holdouts.",
        "correct": sum(p["expected"] == p["predicted"] for p in predictions),
        "total": len(predictions),
        "counts": {
            "fresh_correct": counts["fresh", "fresh"],
            "fresh_as_oxidized": counts["fresh", "oxidized"],
            "oxidized_correct": counts["oxidized", "oxidized"],
            "oxidized_as_fresh": counts["oxidized", "fresh"],
        },
        "predictions": predictions,
        "added_session_holdouts": added_holdouts,
    }


def main():
    parser = argparse.ArgumentParser(description="Train the four-channel fresh/oxidized apple model.")
    parser.add_argument("--data-root", type=Path, default=DATA_ROOT)
    parser.add_argument("--output", type=Path, default=APPLE_MODEL_PATH)
    args = parser.parse_args()

    settings = deepcopy(BANANA_PREPROCESSING)
    # Retain the apple insertion protocol while sharing banana transient rejection.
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
        "training_sources": [{
            "file": r["file"], "sha256": r["sha256"],
            "label": "oxidized" if r["trial"].rotten else "fresh",
            "group": r["trial"].group, "label_basis": r["label_basis"],
            "annotation": r["annotation"], "source": r.get("source"),
        } for r in records],
    }
    model["training_replay"] = []
    for record in records:
        result = predict(model, read_csv(args.data_root / record["file"], CHANNELS))
        model["training_replay"].append({
            "file": record["file"], "expected": "oxidized" if record["trial"].rotten else "fresh",
            "predicted": result["grade"], "score": result["score"],
        })
    model["protocol"] = "First 8 samples form the baseline. Nominal insertion is sample 11; skip 10 transient samples, then analyze samples 21-50. Hampel, 13-point median and 5-point weighted smoothing match the banana preprocessing."
    save_model(model, args.output)
    print(json.dumps({k: v for k, v in validation.items() if k != "predictions"}, indent=2))


if __name__ == "__main__":
    main()
