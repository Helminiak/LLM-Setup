"""Storage invariants; all tests use a disposable database."""
import tempfile
import unittest
import sqlite3
from pathlib import Path

from fleet_store import FleetStore


def sample(ts, *, lane="gpu0", model="model-a", config="sha-a", session="s1", rate=10,
           tokens=4, state="generating", host="5090fe", device="GPU-uuid-0"):
    return dict(ts=ts, host=host, device=device, lane=lane, model=model,
                config=config, session=session, state=state, tps=rate,
                output_delta=tokens, active_requests=1 if state == "generating" else 0,
                queued_requests=0)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "history.db"
        self.store = FleetStore(self.path)

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def test_restart_alias_reuse_and_retry(self):
        self.store.ingest([sample(1000)])
        self.store.ingest([sample(1000)])
        self.store.close()
        self.store = FleetStore(self.path)
        self.store.ingest([sample(1001, model="model-b", config="sha-b")])
        rows = self.store.history(999, 1002)
        self.assertEqual(len(rows), 2)
        self.assertEqual({r["model"] for r in rows}, {"model-a", "model-b"})
        self.assertEqual(self.store.summary(999, 1002, now=1001)["output_tokens"], 8)

    def test_history_recovers_uncompacted_buckets_after_maintenance_gap(self):
        self.store.ingest([sample(1000, tokens=4), sample(1300, tokens=8),
                           sample(1600, tokens=12)])
        self.store.compact(now=1200)
        rows = self.store.history(900, 2000, 60)
        self.assertEqual(sum(r["token_count"] or 0 for r in rows), 24)
        self.assertEqual(len(rows), 3)
        self.store.compact(now=2000)
        again = self.store.history(900, 2000, 60)
        self.assertEqual(sum(r["token_count"] or 0 for r in again), 24)
        self.assertEqual(len(again), 3)

    def test_new_lane_in_latest_compacted_bucket_remains_visible(self):
        self.store.ingest([sample(1000)])
        self.store.compact(now=1200)
        self.store.ingest([sample(1001, lane="gpu1", device="GPU-uuid-1", tokens=7)])
        rows = self.store.history(900, 2000, 60)
        self.assertEqual({r["lane"]: r["token_count"] for r in rows},
                         {"gpu0": 4, "gpu1": 7})

    def test_two_aliases_for_same_lane_instant_count_once(self):
        first = sample(1000)
        second = sample(1000, model="alias-for-same-engine", session="same-other-route")
        self.store.ingest([first, second])
        self.assertEqual(len(self.store.history(999, 1001)), 1)
        self.assertEqual(self.store.summary(999, 1001, now=1000)["output_tokens"], 4)

    def test_aligned_peak_and_effective_average(self):
        rows = [sample(1000.1, rate=10, tokens=4),
                sample(1000.2, lane="gpu1", device="GPU-uuid-1", rate=20, tokens=8),
                sample(1001.1, rate=30, tokens=6)]
        self.store.ingest(rows)
        s = self.store.summary(1000, 1002, now=1001.2)
        self.assertEqual(s["current_tps"], 50)
        self.assertEqual(s["peak_aligned_tps"], 30)
        self.assertEqual(s["effective_wall_tps"], 9)
        self.assertEqual(s["output_tokens"], 18)

    def test_unavailable_is_missing_not_zero(self):
        self.store.ingest([sample(1000, rate=None, tokens=None, state="unavailable")])
        s = self.store.summary(999, 1001, now=1000)
        self.assertIsNone(s["current_tps"])
        self.assertIsNone(s["effective_wall_tps"])
        self.assertEqual(s["lanes_reporting"], 0)
        self.assertTrue(s["incomplete_data"])
        with self.assertRaises(ValueError):
            self.store.ingest([sample(1000, rate=0, state="offline")])

    def test_infrastructure_separation_and_coverage(self):
        background = sample(1000, lane="cpu", device="cpu", rate=50, tokens=20)
        background["role"] = "infrastructure"
        self.store.ingest([sample(1000, rate=10, tokens=4), background])
        s = self.store.summary(999, 1001, now=1000,
                               configured_lanes={("5090fe", "GPU-uuid-0", "gpu0"),
                                                 ("5090fe", "cpu", "cpu"),
                                                 ("mini-pc", "GPU-uuid-mini", "mini")})
        self.assertEqual(s["current_tps"], 60)
        self.assertEqual(s["current_engineering_tps"], 10)
        self.assertEqual(s["engineering_output_tokens"], 4)
        self.assertAlmostEqual(s["coverage"], 2 / 3)
        self.assertTrue(s["incomplete_data"])

    def test_device_change_does_not_collide_in_rollup(self):
        self.store.ingest([sample(1000, device="GPU-old"),
                           sample(1001, device="GPU-new")])
        self.store.compact(now=1200)
        self.assertEqual(len(self.store.history(960, 1020, 60)), 2)

    def test_uncompacted_open_bucket_is_visible_once(self):
        self.store.ingest([sample(1000, rate=10, tokens=4),
                           sample(1001, rate=30, tokens=6)])
        rows = self.store.history(960, 1020, 60)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["token_count"], 10)
        self.assertEqual(rows[0]["tps_peak"], 30)
        self.store.compact(now=1100)
        rows = self.store.history(960, 1020, 60)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["token_count"], 10)

    def test_same_lane_device_flip_in_one_second_counts_one_rate(self):
        self.store.ingest([sample(1000.1, device="GPU-old", rate=10, tokens=4),
                           sample(1000.8, device="GPU-new", rate=20, tokens=5)])
        row = self.store.db.execute("SELECT device,tps,token_count FROM second_lane").fetchone()
        self.assertEqual(row, ("GPU-new", 20, 9))
        summary = self.store.summary(1000, 1001, now=1000.9)
        self.assertEqual(summary["peak_aligned_tps"], 20)
        self.assertEqual(summary["output_tokens"], 9)
        self.assertEqual(summary["current_tps"], 20)

    def test_observed_tokens_without_positive_rate_do_not_claim_zero_peak(self):
        self.store.ingest([sample(1000, rate=None, tokens=4),
                           sample(1001, rate=0, tokens=None, state="idle")])
        summary = self.store.summary(999, 1002, now=1001)
        self.assertEqual(summary["output_tokens"], 4)
        self.assertIsNone(summary["peak_aligned_tps"])

    def test_old_rollup_key_migrates_without_losing_rows(self):
        self.store.close()
        self.path.unlink()
        db = sqlite3.connect(self.path)
        db.execute("""CREATE TABLE rollup (
          resolution INTEGER NOT NULL,bucket INTEGER NOT NULL,
          host TEXT NOT NULL,device TEXT NOT NULL,lane TEXT NOT NULL,
          model TEXT NOT NULL,config TEXT NOT NULL,session TEXT NOT NULL,
          role TEXT NOT NULL,samples INTEGER NOT NULL,valid_samples INTEGER NOT NULL,
          token_count INTEGER,tps_sum REAL NOT NULL,tps_peak REAL,
          PRIMARY KEY(resolution,bucket,lane,model,config,session)) WITHOUT ROWID""")
        db.execute("INSERT INTO rollup VALUES (60,16,'h','GPU-old','l','m','c','s','engineering',1,1,4,10,10)")
        db.commit()
        db.close()
        self.store = FleetStore(self.path)
        self.assertEqual(self.store.history(960, 1020, 60)[0]["device"], "GPU-old")
        self.store.ingest([sample(1060,device="GPU-new")])
        self.store.compact(now=1200)
        self.assertEqual(self.store.history(960, 1020, 60)[0]["device"], "GPU-old")
        self.assertEqual(self.store.history(1020, 1080, 60)[0]["device"], "GPU-new")

    def test_unknown_queue_and_historical_gap_remain_incomplete(self):
        row = sample(1000)
        row["queued_requests"] = None
        self.store.ingest([row])
        configured = {("5090fe", "GPU-uuid-0", "gpu0")}
        result = self.store.summary(999, 1002, now=1000, configured_lanes=configured)
        self.assertIsNone(result["queued_requests"])
        self.assertAlmostEqual(result["window_coverage"], 1/3)
        self.assertTrue(result["incomplete_data"])

    def test_active_request_is_counted_when_decode_rate_is_unknown(self):
        active = sample(1000, rate=None, tokens=None, state="prefill")
        active["active_requests"] = 1
        self.store.ingest([active])
        summary = self.store.summary(999, 1001, now=1000,
                                     configured_lanes={("5090fe", "GPU-uuid-0", "gpu0")})
        self.assertIsNone(summary["current_tps"])
        self.assertEqual(summary["active_requests"], 1)
        self.assertEqual(summary["queued_requests"], 0)

    def test_rollup_idempotence_and_retention(self):
        self.store.ingest([sample(1000), sample(1001)])
        self.store.ingest([sample(1000)])
        self.store.compact(now=1200)
        minute = self.store.history(960, 1020, 60)
        self.assertEqual(minute[0]["token_count"], 8)
        self.assertEqual(minute[0]["samples"], 2)
        self.store.prune(now=1001 + 86401)
        self.assertEqual(self.store.history(999, 1002), [])
        self.assertTrue(self.store.history(960, 1020, 60))
        self.assertTrue(self.store.history(900, 1200, 300))
        self.store.prune(now=1000 + 8 * 86400)
        self.assertEqual(self.store.history(960, 1020, 60), [])
        self.assertTrue(self.store.history(900, 1200, 300))
        self.store.prune(now=1000 + 31 * 86400)
        self.assertEqual(self.store.history(900, 1200, 300), [])


if __name__ == "__main__":
    unittest.main()
