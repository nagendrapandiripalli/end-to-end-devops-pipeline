import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_config import validate_scaling_behavior


class ScalingBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.behavior = {
            direction: {
                "stabilizationWindowSeconds": 300,
                "policies": [{"type": "Percent", "value": 50, "periodSeconds": 60}],
            }
            for direction in ("scaleUp", "scaleDown")
        }

    def test_valid_boundary_values(self):
        self.behavior["scaleUp"]["stabilizationWindowSeconds"] = 0
        self.behavior["scaleDown"]["stabilizationWindowSeconds"] = 3600
        self.behavior["scaleDown"]["policies"][0]["periodSeconds"] = 1800
        self.assertEqual(validate_scaling_behavior(self.behavior), [])

    def test_invalid_windows_and_policy_values(self):
        for value in (True, -1, 3601, "300"):
            with self.subTest(window=value):
                self.behavior["scaleUp"]["stabilizationWindowSeconds"] = value
                self.assertTrue(any("stabilization window" in e for e in validate_scaling_behavior(self.behavior)))
        for value in (False, 0, -1, "10"):
            with self.subTest(value=value):
                self.behavior["scaleDown"]["policies"][0]["value"] = value
                self.assertTrue(any("policy value" in e for e in validate_scaling_behavior(self.behavior)))

    def test_invalid_policy_period_and_type(self):
        self.behavior["scaleUp"]["policies"][0].update(type="Unknown")
        self.assertTrue(any("policy type" in e for e in validate_scaling_behavior(self.behavior)))
        self.behavior["scaleUp"]["policies"][0].update(type="Pods", periodSeconds=1801)
        self.assertTrue(any("policy period" in e for e in validate_scaling_behavior(self.behavior)))

    def test_missing_direction_or_policies(self):
        del self.behavior["scaleUp"]
        self.behavior["scaleDown"]["policies"] = []
        errors = validate_scaling_behavior(self.behavior)
        self.assertIn("HPA scaleUp behavior must be an object", errors)
        self.assertIn("HPA scaleDown must define scaling policies", errors)

    def test_invalid_selection(self):
        self.behavior["scaleDown"]["selectPolicy"] = "First"
        self.assertIn("HPA scaleDown selectPolicy is invalid", validate_scaling_behavior(self.behavior))
