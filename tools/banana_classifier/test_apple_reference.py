"""Contract tests for the provisional apple screening rule, not accuracy estimates."""

import json
import os
from pathlib import Path
import unittest

from banana_classifier import APPLE_MODEL_PATH, predict, read_csv


class AppleReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = json.loads(Path(os.environ.get("APPLE_TEST_MODEL", APPLE_MODEL_PATH)).read_text(encoding="utf-8"))
        assert cls.model["algorithm"] == "acetone_normal_envelope"
        cls.threshold = cls.model["variants"][cls.model["default_variant"]]["threshold_mv"]

    def sample(self, acetone_delta=0, points=80, baseline_shift=0):
        return [tuple(v + baseline_shift + (acetone_delta if c == 3 and i >= 20 else 0)
                      for c, v in enumerate((1100, 850, 1700, 1600))) for i in range(points)]

    def test_reference_replay_is_not_reported_as_validation(self):
        root = Path(__file__).resolve().parents[2] / "output" / "apple_training"
        for source in self.model["training_sources"]:
            self.assertEqual(source["label"], "fresh")
            result = predict(self.model, read_csv(root / source["file"], tuple(f"ch{i}_mv" for i in range(4))))
            self.assertEqual(result["grade"], "fresh")
        self.assertEqual(self.model["validation"]["held_out_recordings"], 0)
        self.assertEqual(self.model["validation"]["positive_reference_recordings"], 0)
        self.assertIsNone(self.model["validation"]["generalization_accuracy"])

    def test_sustained_threshold_boundaries(self):
        for value, grade in ((self.threshold - 1, "fresh"),
                             (self.threshold, "oxidized"), (self.threshold + 1, "oxidized")):
            result = predict(self.model, self.sample(value))
            self.assertEqual(result["grade"], grade)
            self.assertAlmostEqual(result["decision_value_mv"], value)

    def test_retraining_preserves_configured_threshold(self):
        from train_apple import build_normal_reference, load_records
        root = Path(__file__).resolve().parents[2] / "output" / "apple_training"
        profile = json.loads((root / "annotations.json").read_text(encoding="utf-8"))["decision_profile"]
        rebuilt = build_normal_reference(load_records(root, self.model["preprocessing"]),
                                         self.model["preprocessing"], profile, root)
        fitted = rebuilt["variants"][rebuilt["default_variant"]]
        self.assertEqual(fitted["threshold_mv"], self.threshold)
        if "threshold_override_mv" in profile:
            self.assertEqual(fitted["threshold_mv"], profile["threshold_override_mv"])
            self.assertEqual(fitted["threshold_source"], "operator_specified")

    def test_isolated_and_six_point_spikes_are_rejected(self):
        for width in (1, 6):
            samples = self.sample()
            for i in range(30, 30 + width):
                samples[i] = (*samples[i][:3], samples[i][3] + 500)
            self.assertEqual(predict(self.model, samples)["grade"], "fresh")

    def test_other_channels_do_not_trigger_acetone_rule(self):
        samples = self.sample(10)
        for i in range(20, len(samples)):
            samples[i] = (samples[i][0] + 700, samples[i][1] + 500, samples[i][2] + 300, samples[i][3])
        self.assertEqual(predict(self.model, samples)["grade"], "fresh")

    def test_baseline_offset_does_not_change_decision(self):
        first = predict(self.model, self.sample(self.threshold + 20))
        second = predict(self.model, self.sample(self.threshold + 20, baseline_shift=100))
        for key in ("grade", "score", "decision_value_mv"):
            self.assertEqual(first[key], second[key])

    def test_late_sustained_response_is_included(self):
        samples = self.sample(points=90)
        for i in range(65, len(samples)):
            samples[i] = (*samples[i][:3], samples[i][3] + self.threshold + 30)
        self.assertEqual(predict(self.model, samples[:60])["grade"], "fresh")
        self.assertEqual(predict(self.model, samples)["grade"], "oxidized")

    def test_short_capture_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "readings are required"):
            predict(self.model, self.sample(points=49))


if __name__ == "__main__":
    unittest.main()
