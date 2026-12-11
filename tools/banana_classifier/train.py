import argparse
import json
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import numpy as np

from banana_classifier import MODEL_PATH, PREPROCESSING, classify_grade, extract_features, read_csv, sigmoid


DATA_ROOT = Path(__file__).resolve().parents[2] / "output" / "banana_training"
# The two groups labelled rotten sample 1 share a holdout until fruit identity is confirmed.
SESSIONS = (
    ("青香蕉——1", "green_1", 0, "banana_*.csv", "baselin_01.csv"),
    ("正常——香蕉1", "ripe_1", 0, "banana_*.csv", "baseline_01.csv"),
    ("腐烂  _香蕉1", "rotten_1", 1, "banana_*.csv", "baseline_01.csv"),
    ("腐烂——香蕉2", "rotten_2", 1, "banana_*.csv", "baseline_01.csv"),
    ("腐烂香蕉_1", "rotten_1", 1, "[0-9]*.csv", None),
    ("新鲜香蕉_1", "fresh_1", 0, "[0-9]*.csv", None),
)
VARIANTS = {
    "multichannel": tuple(
        f"ch{channel}_{feature}"
        for channel in range(3)
        for feature in ("filtered_peak_mv", "slope_mv_per_sample", "filtered_slope_mv_per_sample")
    ),
    "weighted": ("ch0_filtered_peak_mv", "ch0_slope_mv_per_sample", "ch0_filtered_slope_mv_per_sample"),
    "peak": ("ch0_p95_mv",),
    "mean": ("ch0_mean_mv",),
    "curve": ("ch0_mean_mv", "ch0_p95_mv", "ch0_slope_mv_per_sample"),
}
WEIGHTED_BLEND = (0.90, 0.05, 0.05)
CHANNEL_WEIGHTS = (0.80, 0.10, 0.10)
MULTICHANNEL_BLEND = tuple(
    channel_weight * feature_weight
    for channel_weight in CHANNEL_WEIGHTS
    for feature_weight in WEIGHTED_BLEND
)
L2 = 0.25
GRADE_THRESHOLDS = {"fresh_below": 0.35, "suspect_at_or_above": 0.55}
BANANA_PREPROCESSING = deepcopy(PREPROCESSING)
BANANA_PREPROCESSING["settle_points"] = 10
BANANA_PREPROCESSING["filter"]["median_radius"] = 6


@dataclass(frozen=True)
class Trial:
    group: str
    session: str
    rotten: int
    features: dict


def load_trials(root):
    trials = []
    for folder, group, rotten, pattern, baseline_file in SESSIONS:
        directory = root / folder
        files = sorted(directory.glob(pattern))
        if not files:
            raise ValueError(f"no trial CSVs in {directory}")
        baseline = read_csv(directory / baseline_file) if baseline_file else None
        for path in files:
            try:
                _, features, _, _ = extract_features(read_csv(path), BANANA_PREPROCESSING, baseline)
            except ValueError as error:
                raise ValueError(f"{path}: {error}") from error
            trials.append(Trial(group, folder, rotten, features))
    return trials


def matrix(trials, names):
    return np.array([[trial.features[name] for name in names] for trial in trials])


def training_weights(trials):
    labels = {trial.group: trial.rotten for trial in trials}
    class_counts = Counter(labels.values())
    if len(class_counts) != 2:
        raise ValueError("training requires both rotten and non-rotten fruit")
    group_sessions = Counter(group for group, _ in {(t.group, t.session) for t in trials})
    session_trials = Counter((t.group, t.session) for t in trials)
    return np.array([
        0.5 / (class_counts[t.rotten] * group_sessions[t.group] * session_trials[t.group, t.session])
        for t in trials
    ])


def fit(trials, names, blend=None):
    x = matrix(trials, names)
    y = np.array([t.rotten for t in trials])
    weights = training_weights(trials)
    center = np.average(x, axis=0, weights=weights)
    scale = np.sqrt(np.average((x - center) ** 2, axis=0, weights=weights))
    scale[scale == 0] = 1
    normalized = (x - center) / scale
    if blend is not None:
        mixture = normalized @ blend
        mixture_scale = np.sqrt(np.average(mixture ** 2, weights=weights)) or 1
        normalized = (mixture / mixture_scale)[:, None]
    design = np.column_stack((np.ones(len(x)), normalized))
    penalty = np.diag([0.0] + [L2] * normalized.shape[1])
    beta = np.zeros(design.shape[1])
    for _ in range(50):
        probability = 1 / (1 + np.exp(-np.clip(design @ beta, -40, 40)))
        gradient = design.T @ (weights * (probability - y)) + penalty @ beta
        hessian = design.T @ ((weights * probability * (1 - probability))[:, None] * design) + penalty
        step = np.linalg.solve(hessian, gradient)
        beta -= step
        if np.linalg.norm(step) < 1e-9:
            coefficient = beta[1:] if blend is None else (beta[1] / mixture_scale) * np.array(blend)
            result = {
                "features": list(names),
                "center": center.tolist(),
                "scale": scale.tolist(),
                "coefficient": coefficient.tolist(),
                "intercept": float(beta[0]),
            }
            if blend is not None:
                result["feature_weights"] = list(blend)
            return result
    raise ValueError("logistic regression did not converge")


def validate(trials, names, blend=None):
    counts = {"true_rotten": 0, "missed_rotten": 0, "true_non_rotten": 0, "false_alarms": 0}
    sessions = {}
    groups = sorted({t.group for t in trials})
    for group in groups:
        training = [t for t in trials if t.group != group]
        held = [t for t in trials if t.group == group]
        model = fit(training, names, blend)
        score = model["intercept"] + ((matrix(held, names) - model["center"]) / model["scale"]) @ model["coefficient"]
        for trial, logit in zip(held, score):
            predicted = int(logit >= 0)
            if trial.rotten:
                counts["true_rotten" if predicted else "missed_rotten"] += 1
            else:
                counts["false_alarms" if predicted else "true_non_rotten"] += 1
            session = sessions.setdefault(trial.session, {"correct": 0, "total": 0, "grades": {
                "fresh": 0, "normal": 0, "suspect_rotten": 0,
            }})
            session["correct"] += int(predicted == trial.rotten)
            session["total"] += 1
            session["grades"][classify_grade(sigmoid(logit), GRADE_THRESHOLDS)] += 1
    return {"groups": len(groups), "counts": counts, "sessions": sessions}


def save_model(model, path):
    # Stage beside the destination so the replacement inherits the model directory's ACL.
    staged = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    stream = staged.open("x", encoding="utf-8")
    try:
        with stream:
            stream.write(json.dumps(model, indent=2, ensure_ascii=False) + "\n")
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Train the banana classifier and validate by fruit group.")
    parser.add_argument("--data-root", type=Path, default=DATA_ROOT)
    parser.add_argument("--output", type=Path, default=MODEL_PATH)
    args = parser.parse_args()

    trials = load_trials(args.data_root)
    blends = {"weighted": WEIGHTED_BLEND, "multichannel": MULTICHANNEL_BLEND}
    validation = {name: validate(trials, features, blends.get(name)) for name, features in VARIANTS.items()}
    model = {
        "schema_version": 1,
        "default_variant": "multichannel",
        "preprocessing": BANANA_PREPROCESSING,
        "grade_thresholds": GRADE_THRESHOLDS,
        "l2": L2,
        "variants": {name: fit(trials, features, blends.get(name)) for name, features in VARIANTS.items()},
        "validation": validation,
    }
    model["variants"]["multichannel"]["channel_weights"] = list(CHANNEL_WEIGHTS)
    model["variants"]["multichannel"]["within_channel_weights"] = list(WEIGHTED_BLEND)
    save_model(model, args.output)
    print(json.dumps(validation, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
