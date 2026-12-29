import tempfile
import unittest
from pathlib import Path

from fleet_requests import RequestTracker


def slot(slot_id, task, count, processing=True, **extra):
    return {"id": slot_id, "id_task": task, "is_processing": processing,
            "next_token": [{"n_decoded": count}], **extra}


class RequestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "requests.db"
        self.tracker = RequestTracker(self.path)
        self.key = ("5090fe", "GPU-0", "lane-0", "model-a", "config-a", "session-a")

    def tearDown(self):
        self.tracker.close()
        self.temp.cleanup()

    def observe(self, slots, ts, key=None):
        return self.tracker.observe(*(key or self.key), slots, ts)

    def test_completed_sampled_average_survives_restart_and_idle(self):
        self.observe([slot(0, 1, 0)], 100)
        self.observe([slot(0, 1, 4)], 101)
        self.observe([slot(0, 1, 10)], 102)
        last = self.observe([slot(0, 1, 10, False)], 103)
        self.assertEqual(last["generated_tokens"], 10)
        self.assertEqual(last["last_run_average_tps"], 5)
        self.assertEqual(last["basis"], "sampled")
        self.tracker.close()
        self.tracker = RequestTracker(self.path)
        self.assertEqual(self.tracker.latest(*self.key), last)
        self.assertEqual(self.observe([slot(0, 1, 10, False)], 104), last)

    def test_native_decode_duration_takes_precedence(self):
        self.observe([slot(0, 1, 0)], 100)
        self.observe([slot(0, 1, 10, decode_duration_s=0.5)], 101)
        last = self.observe([slot(0, 1, 10, False)], 102)
        self.assertEqual(last["last_run_average_tps"], 20)
        self.assertEqual(last["basis"], "native")

    def test_concurrent_slots_and_alias_replacement_isolated(self):
        self.observe([slot(0, 1, 0), slot(1, 2, 0)], 100)
        self.observe([slot(0, 1, 4), slot(1, 2, 6)], 101)
        self.observe([slot(0, 1, 4, False), slot(1, 2, 6)], 102)
        self.assertEqual(self.tracker.latest(*self.key)["generated_tokens"], 4)
        replacement = ("5090fe", "GPU-0", "lane-0", "model-b", "config-b", "session-b")
        self.assertIsNone(self.tracker.latest(*replacement))
        self.observe([slot(0, 3, 0)], 103, replacement)
        self.assertIsNone(self.tracker.latest(*replacement))

    def test_missing_telemetry_never_completes(self):
        self.observe([slot(0, 1, 0)], 100)
        self.observe([slot(0, 1, 4)], 101)
        self.assertIsNone(self.observe(None, 102))
        self.assertIsNone(self.observe([], 103))
        self.assertIsNone(self.tracker.latest(*self.key))

    def test_counter_reset_and_zero_token(self):
        self.observe([slot(0, 1, 0)], 100)
        self.observe([slot(0, 1, 8)], 101)
        self.observe([slot(0, 1, 0)], 102)
        last = self.observe([slot(0, 1, 0, False)], 103)
        self.assertEqual(last["generated_tokens"], 0)
        self.assertIsNone(last["last_run_average_tps"])
        self.assertEqual(last["basis"], "unavailable")

    def test_failed_and_replaced_tasks_are_not_last_completed(self):
        self.observe([{"id": 0, "state": "prefill", "request_id": 1, "generated": 0}], 100)
        self.observe([{"id": 0, "state": "error", "request_id": 1, "generated": 0}], 101)
        self.assertIsNone(self.tracker.latest(*self.key))
        self.assertEqual(self.tracker.counts(*self.key)["failed"], 1)
        self.observe([slot(0, 2, 0)], 102)
        self.observe([slot(0, 3, 0)], 103)
        self.assertEqual(self.tracker.counts(*self.key)["unconfirmed"], 1)
        self.assertIsNone(self.tracker.latest(*self.key))


if __name__ == "__main__":
    unittest.main()
