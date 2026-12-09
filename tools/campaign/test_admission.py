#!/usr/bin/env python3
"""Tests for aggregate host admission. No real host state is read: meminfo, PSI and GPU are patched."""
import os
import sys
import tempfile
import unittest
import importlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import admission  # noqa: E402


class Admission(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["ADMISSION_STATE"] = self.tmp
        importlib.reload(admission)
        admission.mem_available_gb = lambda: 40.0
        admission.psi = lambda name: 0.0
        admission.gpu_free_mb = lambda idx: 20000
        self.now = 1_000_000.0

    def test_admits_a_heavy_workload_with_headroom(self):
        ok, v = admission.admit("heavy", 20, 0, "basalt-worker-gpu0", 60, now=self.now)
        self.assertTrue(ok, v)
        self.assertEqual(v["headroom_gb"], 30.0)      # 40 available - 0 leased - 10 reserve
        self.assertIn("lease", v)

    def test_refuses_escalation_beyond_the_class_ceiling(self):
        ok, v = admission.admit("light", 40, None, "some-worker", now=self.now)
        self.assertFalse(ok)
        self.assertIn("ceiling", v["reason"])

    def test_counts_already_leased_memory(self):
        ok, _ = admission.admit("heavy", 20, None, "a", now=self.now)
        self.assertTrue(ok)
        ok2, v2 = admission.admit("heavy", 20, None, "b", now=self.now)   # 40 - 20 leased - 10 = 10 headroom
        self.assertFalse(ok2, v2)
        self.assertEqual(v2["already_leased_gb"], 20)

    def test_expired_leases_do_not_block(self):
        admission.admit("heavy", 20, None, "a", minutes=1, now=self.now)
        ok, v = admission.admit("heavy", 20, None, "b", now=self.now + 120)
        self.assertTrue(ok, v)

    def test_refuses_under_memory_pressure(self):
        admission.psi = lambda name: 25.0 if name == "memory" else 0.0
        ok, v = admission.admit("heavy", 4, None, "a", now=self.now)
        self.assertFalse(ok)
        self.assertIn("pressure", v["reason"])

    def test_refuses_under_io_pressure(self):
        admission.psi = lambda name: 40.0 if name == "io" else 0.0
        ok, v = admission.admit("standard", 4, None, "a", now=self.now)
        self.assertFalse(ok)
        self.assertIn("IO pressure", v["reason"])

    def test_refuses_when_gpu_has_no_headroom(self):
        admission.gpu_free_mb = lambda idx: 512
        ok, v = admission.admit("standard", 4, 1, "a", now=self.now)
        self.assertFalse(ok)
        self.assertIn("headroom", v["reason"])

    def test_unattributed_lease_is_refused(self):
        ok, v = admission.admit("light", 2, None, "", now=self.now)
        self.assertFalse(ok)
        self.assertIn("owner", v["reason"])

    def test_release_frees_the_headroom(self):
        ok, v = admission.admit("heavy", 20, None, "a", now=self.now)
        self.assertTrue(ok)
        rid = v["lease"]["id"]
        self.assertTrue(admission.release(rid, now=self.now))
        ok2, _ = admission.admit("heavy", 20, None, "b", now=self.now)
        self.assertTrue(ok2)

    def test_unknown_class_is_refused(self):
        ok, v = admission.admit("gigantic", 1, None, "a", now=self.now)
        self.assertFalse(ok)
        self.assertIn("unknown class", v["reason"])

    def test_status_reports_leases_and_pressure(self):
        admission.admit("standard", 8, None, "a", now=self.now)
        s = admission.status(now=self.now)
        self.assertEqual(s["leased_gb"], 8)
        self.assertEqual(len(s["leases"]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
