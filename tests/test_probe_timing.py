import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_config import validate_probe_timing


class ProbeTimingTests(unittest.TestCase):
    def test_defaults_and_valid_readiness(self):
        self.assertEqual(validate_probe_timing("startupProbe", {}), [])
        self.assertEqual(validate_probe_timing("readinessProbe", {
            "initialDelaySeconds": 0, "periodSeconds": 10, "timeoutSeconds": 2,
            "failureThreshold": 3, "successThreshold": 2,
        }), [])

    def test_rejects_invalid_timing_types_and_bounds(self):
        for field in ("initialDelaySeconds", "periodSeconds", "timeoutSeconds",
                      "failureThreshold", "successThreshold"):
            for value in (-1, True, "2"):
                with self.subTest(field=field, value=value):
                    self.assertTrue(any(field in error for error in
                                        validate_probe_timing("readinessProbe", {field: value})))
        for field in ("periodSeconds", "timeoutSeconds", "failureThreshold", "successThreshold"):
            with self.subTest(field=field):
                self.assertTrue(validate_probe_timing("readinessProbe", {field: 0}))

    def test_startup_and_liveness_require_single_success(self):
        for name in ("startupProbe", "livenessProbe"):
            with self.subTest(name=name):
                self.assertIn(f"{name} successThreshold must be 1",
                              validate_probe_timing(name, {"successThreshold": 2}))
