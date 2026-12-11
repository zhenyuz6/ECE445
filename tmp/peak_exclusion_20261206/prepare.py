"""Prepare two figures from an unchanged historical UART recording."""
import csv
import hashlib
import json
import sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "banana_classifier"))
from banana_classifier import filter_channel, predict, read_csv

OUT = ROOT / "output" / "figures" / "peak_exclusion_20261206"
OUT.mkdir(parents=True, exist_ok=True)
SOURCE = ROOT / "output" / "banana_detection" / "banana_20261120_130511_d3b0c177.csv"
MODEL = ROOT / "tools" / "banana_classifier" / "model.json"
model = json.loads(MODEL.read_text(encoding="utf-8-sig"))
with SOURCE.open(encoding="utf-8-sig", newline="") as stream:
    records = list(csv.DictReader(stream))
samples = read_csv(SOURCE)
prediction = predict(model, samples)
settings = model["preprocessing"]
baseline = median(row[0] for row in samples[:settings["baseline_points"]])
delta = [row[0] - baseline for row in samples]
onset = prediction["onset_sample"] - 1
analysis = prediction["analysis_start_sample"] - 1
stop = analysis + settings["response_points"]
f = settings["filter"]
padding = f["hampel_radius"] + f["smooth_radius"] + f.get("median_radius", 0)
start = max(0, onset - padding)
smoothed, outliers = filter_channel(delta[start:stop + padding], f)
filtered = smoothed[analysis - start:stop - start]
peak_index = analysis + max(range(len(filtered)), key=filtered.__getitem__)
assert abs(max(filtered) - prediction["features"]["ch0_filtered_peak_mv"]) < .00051
assert len(filtered) == 30
headers = ("ch0_mv", "ch1_mv", "ch2_mv", "ch3_mv", "temperature_c", "humidity_rh_pct")
rows = [{"values": [row[key] for key in headers],
         "elapsed_s": float(row["elapsed_s"]), "mcu_ms": int(row["mcu_ms"])} for row in records]
payload = {
    "source_name": SOURCE.name, "fruit": "banana", "rows": rows,
    "prediction": prediction, "baseline_mv": baseline, "delta": delta,
    "filtered": filtered, "onset_index": onset, "analysis_index": analysis,
    "analysis_stop": stop, "peak_index": peak_index,
    "raw_peak_mv": max(delta), "used_peak_mv": max(filtered),
}
(OUT / "figure_data.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
protected = [SOURCE, MODEL, ROOT / "tools/banana_classifier/apple_model.json",
             ROOT / "tools/banana_classifier/pear_model.json",
             ROOT / "tools/banana_classifier/banana_classifier.py",
             ROOT / "tools/banana_detector/DetectorForm.cs",
             ROOT / "tools/banana_detector/banana_detector.exe"]
hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in protected}
manifest = {
    "source_csv": str(SOURCE), "source_sha256": hashes[str(SOURCE)],
    "model_json": str(MODEL), "model_sha256": hashes[str(MODEL)],
    "recording_samples": len(rows), "baseline_mv": baseline,
    "response_start_sample": onset + 1, "analysis_start_sample": analysis + 1,
    "analysis_last_sample": stop, "excluded_samples": list(range(onset + 1, analysis + 1)),
    "marker_times_s": [rows[onset]["elapsed_s"], rows[analysis]["elapsed_s"]],
    "raw_peak_increment_mv": max(delta), "smoothed_peak_increment_mv": max(filtered),
    "model_grade": prediction["grade"], "model_score": prediction["score"],
    "method": "Existing Hampel filter, 13-point median, 5-point triangular smoothing; skip the first 10 response samples. No fitted parameters or original measurements were changed.",
    "protected_hashes": hashes,
}
(OUT / "provenance.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(json.dumps({key: value for key, value in manifest.items() if key != "protected_hashes"}, indent=2))
