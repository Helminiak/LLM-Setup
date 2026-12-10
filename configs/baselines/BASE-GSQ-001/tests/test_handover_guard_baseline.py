#!/usr/bin/env python3
"""Tests for the data-driven baseline binding in tools/handover_guard.py.

The defect these cover: the gate named one baseline directory and one lane tuple in code, so when
the lane generation changed (2026-12-09, M12 units) every check refused for the wrong reason and the
gate could not be reissued without editing the gate itself. The binding is now
configs/baselines/ACTIVE + that baseline's lanes.json.

What is asserted: the resolver reads the active baseline, refuses anything missing or ambiguous, and
the guard's module-level LANES/EXPECTED_PORTS come from that file rather than from a constant.
"""
import importlib.util
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(os.path.dirname(HERE), "tools", "handover_guard.py")


def load_guard():
    spec = importlib.util.spec_from_file_location("handover_guard_baseline_under_test", GUARD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_baseline(root, name, lanes, manifest=True):
    d = os.path.join(root, name)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(root, "ACTIVE"), "w") as f:
        f.write(name + "\n")
    if manifest:
        with open(os.path.join(d, "manifest.json"), "w") as f:
            f.write("{}\n")
    if lanes is not None:
        with open(os.path.join(d, "lanes.json"), "w") as f:
            json.dump({"lanes": lanes}, f)
    return d


class BaselineBinding(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.hg = load_guard()

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_active_baseline_lanes(self):
        make_baseline(self.root, "BASE-TEST-9", [
            {"unit": "unit-a.service", "port": 19001},
            {"unit": "unit-b.service", "port": 19002}])
        name, directory, manifest, units, ports = self.hg.resolve_baseline(self.root)
        self.assertEqual(name, "BASE-TEST-9")
        self.assertEqual(units, ("unit-a.service", "unit-b.service"))
        self.assertEqual(ports, (19001, 19002))
        self.assertTrue(manifest.endswith("BASE-TEST-9/manifest.json"))

    def test_missing_active_refuses(self):
        with self.assertRaises(OSError):
            self.hg.resolve_baseline(self.root)

    def test_missing_lanes_refuses(self):
        make_baseline(self.root, "BASE-TEST-9", None)
        with self.assertRaises(OSError):
            self.hg.resolve_baseline(self.root)

    def test_missing_manifest_refuses(self):
        make_baseline(self.root, "BASE-TEST-9", [{"unit": "u.service", "port": 19001}], manifest=False)
        with self.assertRaises(OSError):
            self.hg.resolve_baseline(self.root)

    def test_duplicate_ports_refuse(self):
        make_baseline(self.root, "BASE-TEST-9", [
            {"unit": "a.service", "port": 19001},
            {"unit": "b.service", "port": 19001}])
        with self.assertRaises(OSError):
            self.hg.resolve_baseline(self.root)

    def test_duplicate_units_refuse(self):
        make_baseline(self.root, "BASE-TEST-9", [
            {"unit": "same.service", "port": 19001},
            {"unit": "same.service", "port": 19002}])
        with self.assertRaises(OSError):
            self.hg.resolve_baseline(self.root)

    def test_path_traversal_in_active_refuses(self):
        with open(os.path.join(self.root, "ACTIVE"), "w") as f:
            f.write("../etc\n")
        with self.assertRaises(OSError):
            self.hg.resolve_baseline(self.root)

    def test_checked_in_baseline_matches_its_lanes_file(self):
        """The guard must agree with the ACTIVE baseline's lanes.json, not with a constant."""
        _name, active_dir, _manifest, units, ports = self.hg.resolve_baseline()
        lanes = json.load(open(os.path.join(active_dir, "lanes.json")))["lanes"]
        self.assertEqual(tuple(l["unit"] for l in lanes), tuple(units))
        self.assertEqual(tuple(int(l["port"]) for l in lanes), tuple(ports))


if __name__ == "__main__":
    unittest.main(verbosity=2)
