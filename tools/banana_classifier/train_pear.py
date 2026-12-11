"""Build an experimental fresh/oxidized pear rule from labelled recordings."""

import argparse
from copy import deepcopy
import csv
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median

from banana_classifier import PEAR_MODEL_PATH, PREPROCESSING, extract_features, predict, read_csv
from train import save_model


DATA_ROOT = Path(__file__).resolve().parents[2] / "output" / "pear_training"
CHANNELS = tuple(f"ch{i}_mv" for i in range(4))
FEATURES = tuple(
    f"ch{channel}_{feature}"
    for channel in range(4)
    for feature in ("filtered_peak_mv", "slope_mv_per_sample", "filtered_slope_mv_per_sample")
)
CHANNEL_WEIGHTS = (0.25, 0.25, 0.25, 0.25)
WITHIN_CHANNEL_WEIGHTS = (0.90, 0.05, 0.05)
SESSIONS = (("新鲜梨_1", "fresh"), ("氧化梨_1", "oxidized"))


def load_records(root, settings):
    records = []
    for folder, label in SESSIONS:
        paths = sorted((root / folder).glob("*.csv"))
        if not paths:
            raise ValueError(f"no labelled pear recordings in {root / folder}")
        for path in paths:
            samples = read_csv(path, CHANNELS)
            _, features, _, _ = extract_features(samples, settings)
            with path.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            records.append({
                "file": path.relative_to(root).as_posix(),
                "label": label,
                "sha256": sha256(path.read_bytes()).hexdigest(),
                "samples": samples,
                "features": features,
                "baseline_mv": [median(row[c] for row in samples[:settings["baseline_points"]]) for c in range(4)],
                "temperature_c_start_end": [rows[0].get("temperature_c"), rows[-1].get("temperature_c")],
                "humidity_rh_pct_start_end": [rows[0].get("humidity_rh_pct"), rows[-1].get("humidity_rh_pct")],
            })
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=DATA_ROOT)
    parser.add_argument("--output", type=Path, default=PEAR_MODEL_PATH)
    args = parser.parse_args()

    # Use the same ten-empty-sample protocol as the apple mode.
    settings = deepcopy(PREPROCESSING)
    settings["exposure_start_index"] = 10
    records = load_records(args.data_root, settings)
    references = {
        label: [mean(r["features"][name] for r in records if r["label"] == label) for name in FEATURES]
        for label in ("fresh", "oxidized")
    }
    for name, fresh, oxidized in zip(FEATURES, references["fresh"], references["oxidized"]):
        if abs(oxidized - fresh) < 1e-6:
            raise ValueError(f"the current references do not separate feature {name}")

    fitted = {
        "features": list(FEATURES),
        "fresh_reference": references["fresh"],
        "oxidized_reference": references["oxidized"],
        "channel_weights": list(CHANNEL_WEIGHTS),
        "within_channel_weights": list(WITHIN_CHANNEL_WEIGHTS),
        "feature_weights": [channel * feature for channel in CHANNEL_WEIGHTS for feature in WITHIN_CHANNEL_WEIGHTS],
    }
    model = {
        "schema_version": 1,
        "fruit": "pear",
        "algorithm": "reference_interpolation",
        "status": "experimental_two_reference_rule",
        "channel_count": 4,
        "positive_label": "oxidized",
        "negative_label": "fresh",
        "default_variant": "pear_four_channel_reference",
        "preprocessing": settings,
        "grade_thresholds": {"fresh_below": 0.5, "suspect_at_or_above": 0.5},
        "grade_labels": {"fresh": "fresh", "normal": "uncertain", "suspect_rotten": "oxidized"},
        "variants": {"pear_four_channel_reference": fitted},
        "score_definition": "Weighted interpolation: fresh reference=0, oxidized reference=1; display is clipped to [0,1]. Not a probability.",
        "validation": {
            "method": "not available: one recording per class",
            "held_out_recordings": 0,
            "generalization_accuracy": None,
            "scope": "Reference replay does not estimate performance on another pear or recording.",
        },
        "protocol": "About one sample per second; first 8 samples set the baseline, samples 11-40 supply response features. Input CSVs have no timestamps.",
        "limitations": [
            "Only one fresh and one oxidized recording are available.",
            "Humidity increased more in the oxidized recording and may contribute to the sensor differences.",
            "The labels describe freshness/oxidation, not spoilage or food safety.",
        ],
        "training_sources": [{k: r[k] for k in ("file", "label", "sha256")} for r in records],
    }
    model["reference_replay"] = []
    for record in records:
        result = predict(model, record["samples"])
        model["reference_replay"].append({
            "file": record["file"], "expected": record["label"],
            "predicted": result["grade"], "score": result["score"],
        })
    save_model(model, args.output)

    analysis = {
        "response_sample_range_inclusive": [11, 40],
        "slope_sample_range_inclusive": [11, 25],
        "units": {"peak_increment": "mV above each recording's baseline", "slope": "mV/sample"},
        "records": [{**{k: v for k, v in r.items() if k != "samples"}, "sample_count": len(r["samples"])} for r in records],
        "reference_replay": model["reference_replay"],
        "validation": model["validation"],
    }
    analysis_path = args.output.with_name(args.output.stem + "_analysis.json")
    save_model(analysis, analysis_path)
    print(json.dumps({"model": str(args.output), "analysis": str(analysis_path),
                      "reference_replay": model["reference_replay"], "validation": model["validation"]}, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
