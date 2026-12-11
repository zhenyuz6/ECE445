import argparse
import csv
import json
import math
from pathlib import Path
from statistics import mean, median


MODEL_PATH = Path(__file__).with_name("model.json")
APPLE_MODEL_PATH = Path(__file__).with_name("apple_model.json")
PEAR_MODEL_PATH = Path(__file__).with_name("pear_model.json")
CHANNELS = ("ch0_mv", "ch1_mv", "ch2_mv")
PREPROCESSING = {
    "baseline_points": 8,
    "search_points": 30,
    "minimum_rise_mv": 10,
    "mad_multiplier": 5,
    "consecutive_points": 3,
    "response_points": 30,
    "slope_points": 15,
    "filter": {
        "hampel_radius": 3,
        "hampel_sigma": 3,
        "minimum_spike_mv": 12,
        "smooth_radius": 2,
    },
}


def read_csv(path, channels=CHANNELS):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(channels).issubset(reader.fieldnames or ()):
            raise ValueError(f"{path}: expected {', '.join(channels)}")
        rows = []
        for row in reader:
            try:
                sample = tuple(float(row[channel]) for channel in channels)
                if not all(math.isfinite(value) for value in sample):
                    raise ValueError
            except (TypeError, ValueError) as error:
                raise ValueError(f"{path}: invalid reading at line {reader.line_num}") from error
            rows.append(sample)
        return rows


def linear_slope(values):
    offsets = [index - (len(values) - 1) / 2 for index in range(len(values))]
    return sum(x * y for x, y in zip(offsets, values)) / sum(x * x for x in offsets)


def filter_channel(values, settings):
    cleaned = list(values)
    outliers = []
    radius = settings["hampel_radius"]
    minimum = settings["minimum_spike_mv"]
    for i, value in enumerate(values):
        window = values[max(0, i - radius):i + radius + 1]
        center = median(window)
        mad = median(abs(v - center) for v in window)
        limit = max(minimum, settings["hampel_sigma"] * 1.4826 * mad)
        if abs(value - center) <= limit:
            continue

        # Require a local spike so a sustained step or ramp is preserved.
        neighbors = values[max(0, i - 1):i] + values[i + 1:i + 2]
        if value > max(neighbors) + minimum or value < min(neighbors) - minimum:
            cleaned[i] = center
            outliers.append(i)

    radius = settings.get("median_radius", 0)
    if radius:
        cleaned = [median(cleaned[max(0, i - radius):i + radius + 1]) for i in range(len(cleaned))]

    smooth = []
    radius = settings["smooth_radius"]
    for i in range(len(cleaned)):
        indices = range(max(0, i - radius), min(len(cleaned), i + radius + 1))
        weights = [radius + 1 - abs(j - i) for j in indices]
        smooth.append(sum(w * cleaned[j] for j, w in zip(indices, weights)) / sum(weights))
    return smooth, outliers


def extract_features(samples, settings, baseline=None):
    baseline_points = settings["baseline_points"]
    first_search = baseline_points if baseline is None else 0
    if baseline is None:
        baseline = samples[:baseline_points]
    if len(baseline) < baseline_points:
        raise ValueError(f"at least {baseline_points} pre-exposure readings are required")

    centers = tuple(median(channel) for channel in zip(*baseline))
    limits = tuple(
        max(settings["minimum_rise_mv"],
            settings["mad_multiplier"] * median(abs(value - center) for value in channel))
        for channel, center in zip(zip(*baseline), centers)
    )
    delta = [tuple(value - center for value, center in zip(sample, centers)) for sample in samples]
    onset = settings.get("exposure_start_index")
    if onset is None:
        rising = [sum(value >= limit for value, limit in zip(sample, limits)) >= 2 for sample in delta]
        streak = settings["consecutive_points"]
        search_end = min(first_search + settings["search_points"], len(samples) - streak + 1)
        onset = next((i for i in range(first_search, search_end) if all(rising[i:i + streak])), None)
    if onset is None:
        raise ValueError("no sustained sensor rise in the onset search window")

    settle_points = settings.get("settle_points", 0)
    analysis_start = onset + settle_points
    response = (delta[analysis_start:] if settings.get("response_mode") == "remaining_recording"
                else delta[analysis_start:analysis_start + settings["response_points"]])
    if len(response) < settings["response_points"]:
        required = settle_points + settings["response_points"]
        raise ValueError(f"at least {required} readings are required from onset")
    response_channels = tuple(zip(*response))
    sorted_ch0 = sorted(response_channels[0])
    position = 0.95 * (len(sorted_ch0) - 1)
    lower = math.floor(position)
    peak = sorted_ch0[lower] + (position - lower) * (sorted_ch0[lower + 1] - sorted_ch0[lower])

    filter_settings = settings.get("filter", PREPROCESSING["filter"])
    padding = (filter_settings["hampel_radius"] + filter_settings["smooth_radius"]
               + filter_settings.get("median_radius", 0))
    start = max(0, onset - padding)
    stop = analysis_start + len(response)
    features = {"ch0_p95_mv": peak}
    trace = []
    outlier_samples = []
    for channel, raw in enumerate(response_channels):
        smooth, outliers = filter_channel(
            [row[channel] for row in delta[start:stop + padding]], filter_settings
        )
        filtered = smooth[analysis_start - start:stop - start]
        prefix = f"ch{channel}"
        features[f"{prefix}_mean_mv"] = mean(raw)
        features[f"{prefix}_slope_mv_per_sample"] = linear_slope(raw[:settings["slope_points"]])
        features[f"{prefix}_filtered_peak_mv"] = max(filtered)
        features[f"{prefix}_filtered_slope_mv_per_sample"] = linear_slope(filtered[:settings["slope_points"]])
        sustained_points = settings.get("sustained_points", 0)
        if sustained_points:
            if not 1 <= sustained_points <= len(filtered):
                raise ValueError("invalid sustained response window")
            features[f"{prefix}_sustained_peak_mv"] = max(
                min(filtered[i:i + sustained_points])
                for i in range(len(filtered) - sustained_points + 1)
            )
        if channel == 0:
            trace = [round(value + centers[channel], 3) for value in smooth[onset - start:stop - start]]
            outlier_samples = [i + start + 1 for i in outliers if onset <= i + start < stop]
    return onset + 1, features, trace, outlier_samples


def sigmoid(score):
    tail = math.exp(-abs(score))
    return 1 / (1 + tail) if score >= 0 else tail / (1 + tail)


def classify_grade(score, thresholds):
    if thresholds is None:
        return "suspect_rotten" if score >= 0.5 else "fresh"
    if score < thresholds["fresh_below"]:
        return "fresh"
    if score >= thresholds["suspect_at_or_above"]:
        return "suspect_rotten"
    return "normal"


def predict(model, samples, baseline=None, variant=None):
    if model["schema_version"] != 1:
        raise ValueError("unsupported model schema version")
    variant = variant or model["default_variant"]
    if variant not in model["variants"]:
        raise ValueError(f"unknown model variant: {variant}")
    channel_count = model.get("channel_count", 3)
    if any(len(sample) != channel_count for sample in samples):
        raise ValueError(f"expected {channel_count} sensor channels per sample")
    fitted = model["variants"][variant]
    onset, features, trace, outlier_samples = extract_features(samples, model["preprocessing"], baseline)
    algorithm = model.get("algorithm", "logistic_regression")
    if algorithm == "acetone_normal_envelope":
        # Operator-defined screening against a normal reference envelope.
        # This index is not a probability of natural oxidation.
        value = features["ch3_sustained_peak_mv"]
        width = fitted["score_width_mv"]
        if width <= 0 or fitted["threshold_mv"] <= 0:
            raise ValueError("invalid acetone reference threshold")
        score = sigmoid((value - fitted["threshold_mv"]) / width)
        positive = value >= fitted["threshold_mv"]
    elif algorithm == "reference_interpolation":
        # Zero matches the fresh reference; one matches the oxidized reference.
        # This two-reference score is not a calibrated class probability.
        reference_score = sum(
            weight * (features[name] - fresh) / (oxidized - fresh)
            for name, fresh, oxidized, weight in zip(
                fitted["features"], fitted["fresh_reference"],
                fitted["oxidized_reference"], fitted["feature_weights"]
            )
        )
        score = max(0.0, min(1.0, reference_score))
        positive = reference_score >= 0.5
    else:
        logit = fitted["intercept"] + sum(
            coefficient * (features[name] - center) / scale
            for name, center, scale, coefficient in zip(
                fitted["features"], fitted["center"], fitted["scale"], fitted["coefficient"]
            )
        )
        score = sigmoid(logit)
        positive = logit >= 0
    fruit = model.get("fruit", "banana")
    grade = classify_grade(score, model.get("grade_thresholds"))
    result = {
        "fruit": fruit,
        "label": model.get("positive_label", "rotten") if positive else model.get("negative_label", "not_rotten"),
        "grade": model.get("grade_labels", {}).get(grade, grade),
        "score": round(score, 4),
        "variant": variant,
        "onset_sample": onset,
        "analysis_start_sample": onset + model["preprocessing"].get("settle_points", 0),
        "filtered_ch0_mv": trace,
        "outlier_samples": outlier_samples,
        "features": {name: round(value, 3) for name, value in features.items()},
    }
    if fruit == "banana":
        result["rotten_score"] = result["score"]
    if model.get("algorithm") == "reference_interpolation":
        result["reference_score"] = round(reference_score, 4)
    if algorithm == "acetone_normal_envelope":
        result["decision_signal"] = "ch3_sustained_peak_mv"
        result["decision_value_mv"] = round(value, 3)
        result["decision_threshold_mv"] = fitted["threshold_mv"]
    return result


def main():
    parser = argparse.ArgumentParser(description="Classify a fruit from its UART collector CSV.")
    parser.add_argument("csv", type=Path, help="continuous capture beginning with empty-chamber readings")
    parser.add_argument("--baseline", type=Path, help="separate empty-chamber CSV for legacy captures")
    parser.add_argument("--fruit", choices=("banana", "apple", "pear"), default="banana")
    parser.add_argument("--model", type=Path, help="override the selected fruit's model JSON")
    parser.add_argument("--variant", help="override the model's default variant")
    args = parser.parse_args()
    try:
        model_path = args.model or {"banana": MODEL_PATH, "apple": APPLE_MODEL_PATH, "pear": PEAR_MODEL_PATH}[args.fruit]
        model = json.loads(model_path.read_text(encoding="utf-8"))
        channels = tuple(f"ch{i}_mv" for i in range(model.get("channel_count", 3)))
        baseline = read_csv(args.baseline, channels) if args.baseline is not None else None
        result = predict(model, read_csv(args.csv, channels), baseline, args.variant)
    except (OSError, ValueError, KeyError, csv.Error) as error:
        parser.exit(2, f"inconclusive: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
