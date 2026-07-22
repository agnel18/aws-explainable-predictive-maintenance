import importlib
import os
import sys
import unittest

os.environ.setdefault("AWS_EC2_METADATA_DISABLED", "true")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "test")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "test")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
os.environ.setdefault("TABLE_NAME", "test-table")
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
app = importlib.import_module("app")


class AnalyzeTests(unittest.TestCase):
    def test_healthy_window_has_no_rul(self):
        result = app.analyze([1.8, 1.9, 1.8, 1.85, 1.82, 1.79, 1.81, 1.8])
        self.assertEqual(result["state"], "OK")
        self.assertIsNone(result["rul_low"])
        self.assertIn("No ALARM projected", result["explanation"])

    def test_rising_window_has_warn_and_rul(self):
        result = app.analyze([3.0, 3.3, 3.7, 4.1, 4.6, 5.1, 5.7, 6.3])
        self.assertEqual(result["state"], "WARN")
        self.assertGreater(result["slope"], 0)
        self.assertIsNotNone(result["rul_low"])
        self.assertLessEqual(result["rul_low"], result["rul_high"])

    def test_alarm_window_requests_immediate_inspection(self):
        result = app.analyze([5.5, 5.9, 6.2, 6.6, 6.9, 7.2, 7.4, 7.6])
        self.assertEqual(result["state"], "ALARM")
        self.assertIsNone(result["rul_low"])
        self.assertIn("Inspect now", result["explanation"])


if __name__ == "__main__":
    unittest.main()
