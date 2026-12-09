#!/usr/bin/env python3
"""Acceptance test for mem_slope.py against data whose answer is known.

The tool was written by the MacBook Air worker and only "ran" until this test existed: on the live file it
reported no samples after warmup, which is correct but proves nothing about its arithmetic. Synthetic data
with a known slope and a known engine-generation change does.
"""
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "mem_slope.py")


def synthetic(n=241, step=30.0, slope_mb_per_h=600.0, pid_switch_at_h=1.0):
    random.seed(7)
    rows = []
    for i in range(n):
        t = i * step
        anon = 10000 + slope_mb_per_h * (t / 3600) + random.uniform(-4, 4)
        rows.append({
            "ts": 1796840000.0 + t, "t_h": t / 3600,
            "anon_mb": round(anon, 1), "rss_mb": round(anon + 1900, 1),
            "swap_mb": 0, "cg_high_events": 0,
            "engine_pid": 1234 if (t / 3600) < pid_switch_at_h else 5678,
        })
    return rows


class MemSlopeMatchesKnownTruth(unittest.TestCase):
    def run_tool(self, rows, warmup=900):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            f.write("\n".join(json.dumps(r) for r in rows) + "\n")
            path = f.name
        try:
            out = subprocess.run([sys.executable, TOOL, "--path", path, "--warmup-seconds", str(warmup)],
                                 capture_output=True, text=True, timeout=60)
            self.assertEqual(out.returncode, 0, out.stderr)
            return json.loads(out.stdout)
        finally:
            os.unlink(path)

    def test_recovers_a_known_slope(self):
        res = self.run_tool(synthetic(slope_mb_per_h=600.0))
        self.assertAlmostEqual(res["anon_slope_mb_per_hour"], 600.0, delta=5.0)
        self.assertAlmostEqual(res["rss_slope_mb_per_hour"], 600.0, delta=5.0)
        self.assertEqual(res["growth"], "growing")

    def test_flat_series_is_settling(self):
        res = self.run_tool(synthetic(slope_mb_per_h=0.0))
        self.assertAlmostEqual(res["anon_slope_mb_per_hour"], 0.0, delta=2.0)
        self.assertEqual(res["growth"], "settling")

    def test_reports_the_engine_generation_change(self):
        res = self.run_tool(synthetic(pid_switch_at_h=1.0))
        self.assertEqual(len(res["pid_changes"]), 1, res["pid_changes"])
        change = res["pid_changes"][0]
        self.assertEqual((change["from"], change["to"]), (1234, 5678))
        self.assertAlmostEqual(change["t_h"], 1.0, delta=0.05)

    def test_warmup_excludes_samples(self):
        rows = synthetic()
        res = self.run_tool(rows, warmup=900)
        self.assertLess(res["samples_used"], len(rows))
        self.assertEqual(res["warmup_seconds_excluded"], 900)

    def test_too_short_a_series_is_an_error_not_a_zero(self):
        out = subprocess.run([sys.executable, TOOL, "--path", "/dev/null", "--warmup-seconds", "900"],
                             capture_output=True, text=True, timeout=60)
        self.assertNotEqual(out.returncode, 0, "empty input must fail, not report a 0 MB/h slope")
        blob = (out.stdout or "") + (out.stderr or "")
        self.assertIn("error", blob.lower(), blob)


if __name__ == "__main__":
    unittest.main(verbosity=2)
