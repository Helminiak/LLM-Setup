"""Regression checks for the deployed dashboard candidate; no live services touched."""
import importlib.util
import pathlib
import unittest
from unittest.mock import patch

PATH = pathlib.Path(__file__).with_name("fleet-reality.py")
spec = importlib.util.spec_from_file_location("fleet_reality", PATH)
reality = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reality)


class CandidateTests(unittest.TestCase):
    def test_basalt_binary_is_server(self):
        with patch.object(reality, "_comm", return_value="basalt"), patch.object(
            reality, "_cmdline", return_value=["/opt/bin/basalt", "--serve", "--model", "/models/real.basalt"]
        ):
            self.assertTrue(reality.is_model_server(123))

    def test_old_model_history_survives_unload_and_stale_host(self):
        reality.TREND.clear()
        reality.record_trend("5090fe", "online", [{"id": "gpu0/config-a", "model": "A", "rate": 7}], [], 1000)
        reality.record_trend("5090fe", "online", [], [], 1001)
        old = reality.trend_snapshot("5090fe", 1001, False)
        self.assertTrue(old["stale"])
        self.assertEqual(old["models"]["gpu0/config-a"]["points"], [[1000, 7]])

    def test_wall_clock_timestamp_and_axes(self):
        self.assertIn("new Date(t*1000)", reality.PAGE)
        self.assertIn("output tokens per second by time", reality.PAGE)
        with patch.object(reality.time, "time", return_value=1730000000), patch.object(
            reality.time, "monotonic", return_value=100
        ):
            self.assertEqual(reality.fleet_payload()["now"], 1730000000)


if __name__ == "__main__":
    unittest.main()
