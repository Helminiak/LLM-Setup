#!/usr/bin/env python3
"""Routing decisions proven against the retained corrected paired results, without inference.

Run: python3 test_routing.py
Every assertion is a case the owner's corrected routing policy names explicitly, plus the
negative cases that would make the table dangerous if they regressed (interpolation, mixing
historical/assisted results, routing a failed task to a local lane, self-scored provenance).
"""
import hashlib
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import routing  # noqa: E402

TABLE = routing.load()
HERE = os.path.dirname(os.path.abspath(__file__))


class RouteByRule(unittest.TestCase):
    def test_only_gpu0_passed(self):
        for task in ("q18", "q71", "q73"):
            lane, basis = routing.choose(task, TABLE)
            self.assertEqual(lane, "gpu0", (task, basis))

    def test_only_gpu1_passed_uses_gpu1(self):
        self.assertEqual(routing.choose("q10", TABLE)[0], "gpu1")
        table = {"tasks": {"x": {"gpu0": {"verdict": "reject"}, "gpu1": {"verdict": "pass"}}}}
        self.assertEqual(routing.choose("x", table)[0], "gpu1")

    def test_both_passed_prefers_basalt(self):
        for task in ("q08", "q11", "q43", "q47", "q77"):
            lane, basis = routing.choose(task, TABLE)
            self.assertEqual(lane, "gpu0", (task, basis))
            self.assertIn("both passed", basis)

    def test_gpu1_concurrent_alternative_for_both_passed(self):
        lane, basis = routing.choose("q08", TABLE, available=("gpu1",))
        self.assertEqual(lane, "gpu1")
        self.assertIn("concurrent", basis)

    def test_busy_nonshared_lane_does_not_fall_back_to_failed_lane(self):
        # GPU1 failed q18, so GPU0 busy must not send q18 to GPU1.
        lane, basis = routing.choose("q18", TABLE, available=("gpu1",))
        self.assertEqual(lane, "delegation", basis)

    def test_gpu1_only_unavailable_does_not_fall_back_to_failed_gpu0(self):
        lane, basis = routing.choose("q10", TABLE, available=("gpu0",))
        self.assertEqual(lane, "delegation", basis)

    def test_neither_passed_never_gets_a_gpu(self):
        for task in ("q12", "q23"):
            self.assertEqual(routing.choose(task, TABLE)[0], "delegation", task)

    def test_unknown_task_is_not_interpolated(self):
        lane, basis = routing.choose("q100", TABLE)
        self.assertEqual(lane, "delegation")
        self.assertIn("no retained paired corrected result", basis)

    def test_provenance_exclusions_preserved(self):
        for task in ("q43", "q45", "q47"):
            self.assertIn(task, TABLE["provenance_exclusions"]["deepseek"])
        # q43/q47 passed locally, so local route is allowed; q45 passed on neither lane
        # must not be delegated to its DeepSeek author for self-scoring.
        self.assertEqual(routing.choose("q43", TABLE)[0], "gpu0")
        self.assertEqual(routing.choose("q47", TABLE)[0], "gpu0")
        self.assertEqual(routing.choose("q45", TABLE)[0], "escalation")

    def test_only_frozen_26_carry_routes(self):
        expected = json.load(open(os.path.join(HERE, "FROZEN-SUBSET.json")))["accepted"]
        expected = sorted(x["task"] for x in expected)
        self.assertEqual(sorted(TABLE["tasks"]), expected)
        self.assertEqual(len(expected), 26)

    def test_routing_table_is_bound_to_corrected_qualification_record(self):
        src = TABLE["source"]
        path = os.path.join(HERE, "QUALIFICATION-CORRECTED-1215.json")
        self.assertTrue(os.path.exists(path))
        self.assertEqual(
            hashlib.sha256(open(path, "rb").read()).hexdigest(),
            src["qualification_record_sha256"])

    def test_unavailable_both_passed_returns_delegation(self):
        lane, _ = routing.choose("q08", TABLE, available=())
        self.assertEqual(lane, "delegation")


if __name__ == "__main__":
    unittest.main(verbosity=2)
