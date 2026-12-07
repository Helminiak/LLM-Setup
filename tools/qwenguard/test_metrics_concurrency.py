"""The metrics file is evidence: concurrent writers must not tear a line.

The server is a ThreadingTCPServer, so two in-flight requests can reach log_record at once.
A truncated/mixed JSONL line would look like missing telemetry, not a bug, so it is worth pinning.
"""
import importlib
import json
import os
import sys
import threading
import unittest

sys.path.insert(0, ".")


class TestMetricsConcurrency(unittest.TestCase):
    def setUp(self):
        self.path = "/tmp/qwenguard_metrics_concurrency.jsonl"
        if os.path.exists(self.path):
            os.remove(self.path)
        import qwenguard as qg
        self.qg = qg
        self._orig = qg.METRICS
        qg.METRICS = self.path

    def tearDown(self):
        self.qg.METRICS = self._orig
        if os.path.exists(self.path):
            os.remove(self.path)

    def test_parallel_writes_produce_valid_jsonl(self):
        n_threads, per_thread = 12, 60
        payload = "x" * 400  # long enough that an unsynchronised write could interleave

        def work(t):
            for i in range(per_thread):
                self.qg.log_record({"thread": t, "i": i, "pad": payload})

        threads = [threading.Thread(target=work, args=(t,)) for t in range(n_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        with open(self.path) as f:
            lines = f.read().splitlines()

        self.assertEqual(len(lines), n_threads * per_thread,
                         "a line was lost or merged under concurrency")
        seen = set()
        for line in lines:
            rec = json.loads(line)          # raises if any line is torn
            self.assertEqual(len(rec["pad"]), 400)
            seen.add((rec["thread"], rec["i"]))
        self.assertEqual(len(seen), n_threads * per_thread, "duplicate or missing records")

    def test_log_record_never_raises(self):
        # A bad path must not propagate into the request path.
        self.qg.METRICS = "/proc/definitely/not/writable.jsonl"
        self.qg.log_record({"a": 1})  # must not raise


if __name__ == "__main__":
    unittest.main(verbosity=2)
