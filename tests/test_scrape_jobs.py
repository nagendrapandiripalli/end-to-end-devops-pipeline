import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_config import validate_scrape_jobs


class ScrapeJobsTests(unittest.TestCase):
    def test_valid_static_and_discovered_jobs(self):
        config = {"scrape_configs": [
            {"job_name": "application", "static_configs": [{"targets": ["app:80"]}]},
            {"job_name": "node_exporter", "dns_sd_configs": [{"names": ["nodes"]}]},
        ]}
        self.assertEqual(validate_scrape_jobs(config), [])

    def test_reports_duplicate_and_missing_jobs(self):
        errors = validate_scrape_jobs({"scrape_configs": [
            {"job_name": "application"}, {"job_name": "application"},
        ]})
        self.assertIn("Duplicate Prometheus scrape job: application", errors)
        self.assertIn("Prometheus example job missing: node_exporter", errors)

    def test_rejects_invalid_static_targets(self):
        for targets in ([], [""], [42], None):
            with self.subTest(targets=targets):
                errors = validate_scrape_jobs({"scrape_configs": [
                    {"job_name": "application", "static_configs": [{"targets": targets}]},
                    {"job_name": "node_exporter"},
                ]})
                self.assertIn("Prometheus job application must have nonempty static targets", errors)

    def test_rejects_missing_jobs_and_invalid_job_shapes(self):
        self.assertEqual(validate_scrape_jobs(None), ["Prometheus must define scrape jobs"])
        errors = validate_scrape_jobs({"scrape_configs": [None, {"job_name": " "}]})
        self.assertIn("Prometheus scrape job must be an object", errors)
        self.assertIn("Prometheus scrape job must have a name", errors)
