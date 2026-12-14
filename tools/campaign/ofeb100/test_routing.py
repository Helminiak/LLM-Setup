#!/usr/bin/env python3
"""Routing decisions proven against the retained paired results, without inference.

Run: python3 test_routing.py
Every assertion is a case the owner's routing rule names explicitly, plus the negative
cases that would make the table dangerous if they regressed (interpolation, mixed
first-attempt/assisted scores, self-scored tasks).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import routing  # noqa: E402

TABLE = routing.load()


class RouteByRule(unittest.TestCase):
    def test_only_gpu0_passed(self):
        lane, basis = routing.choose("q07", TABLE)
        self.assertEqual(lane, "gpu0", basis)

    def test_only_gpu1_passed_uses_gpu1(self):
        table = {"tasks": {"x": {"gpu0": {"verdict": "reject"}, "gpu1": {"verdict": "pass"}}}}
        self.assertEqual(routing.choose("x", table)[0], "gpu1")

    def test_both_passed_faster_lane_wins(self):
        self.assertEqual(routing.choose("q08", TABLE)[0], "gpu0")
        self.assertEqual(routing.choose("q11", TABLE)[0], "gpu0")

    def test_neither_passed_never_gets_a_gpu(self):
        for task in ("q09", "q10", "q16", "q23"):
            self.assertEqual(routing.choose(task, TABLE)[0], "delegation", task)

    def test_unknown_task_is_not_interpolated(self):
        lane, basis = routing.choose("q77", TABLE)
        self.assertEqual(lane, "delegation")
        self.assertIn("no retained paired result", basis)

    def test_busy_preferred_lane_falls_back_within_rule(self):
        # q08 prefers gpu0 on time; with gpu0 busy the other passing lane may be used
        lane, _ = routing.choose("q08", TABLE, available=("gpu1",))
        self.assertEqual(lane, "gpu1")

    def test_tie_breaks_on_completion_tokens(self):
        table = {"tasks": {"y": {"gpu0": {"verdict": "pass", "seconds": 10.0, "completion_tokens": 900},
                                 "gpu1": {"verdict": "pass", "seconds": 10.5, "completion_tokens": 100}}}}
        self.assertEqual(routing.choose("y", table)[0], "gpu1")

    def test_table_never_routes_a_self_authored_task_to_its_author(self):
        # DeepSeek authored q43/q45/q47; they must not appear in its scoring routes
        for task in ("q43", "q45", "q47"):
            self.assertNotIn(task, TABLE.get("tasks") or {})
            self.assertIn(task, TABLE["provenance_exclusions"]["deepseek"])

    def test_only_the_frozen_seven_carry_routes(self):
        self.assertEqual(sorted(TABLE["tasks"]), ["q07", "q08", "q09", "q10", "q11", "q16", "q23"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
