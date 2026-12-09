"""Bounded SQLite telemetry history for the read-only fleet dashboard.

The caller supplies backend-validated accepted output-token deltas. A rate alone
is never converted into a token count. All timestamps are UTC Unix seconds.
"""
from __future__ import annotations

import math
import sqlite3
import threading
import time
from pathlib import Path

RAW_SECONDS = 86400
MINUTE_SECONDS = 7 * 86400
FIVE_MIN_SECONDS = 30 * 86400
SCHEMA = """
CREATE TABLE IF NOT EXISTS sample (
  host TEXT NOT NULL, device TEXT NOT NULL, lane TEXT NOT NULL,
  model TEXT NOT NULL, config TEXT NOT NULL, session TEXT NOT NULL,
  ts_ms INTEGER NOT NULL, state TEXT NOT NULL, role TEXT NOT NULL,
  tps REAL, output_delta INTEGER, active_requests INTEGER, queued_requests INTEGER,
  PRIMARY KEY(lane, model, config, session, ts_ms)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS sample_window ON sample(ts_ms, lane);
CREATE INDEX IF NOT EXISTS sample_identity ON sample(lane, model, config, ts_ms);
CREATE UNIQUE INDEX IF NOT EXISTS sample_one_lane_per_instant ON sample(host, device, lane, ts_ms);
CREATE TABLE IF NOT EXISTS rollup (
  resolution INTEGER NOT NULL, bucket INTEGER NOT NULL,
  host TEXT NOT NULL, device TEXT NOT NULL, lane TEXT NOT NULL,
  model TEXT NOT NULL, config TEXT NOT NULL, session TEXT NOT NULL,
  role TEXT NOT NULL,
  samples INTEGER NOT NULL, valid_samples INTEGER NOT NULL,
  token_count INTEGER, tps_sum REAL NOT NULL, tps_peak REAL,
  PRIMARY KEY(resolution, bucket, lane, model, config, session)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS rollup_window ON rollup(resolution, bucket, lane);
"""


def _number(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value)


def _clean(row):
    keys = ("host", "device", "lane", "model", "config", "session")
    identity = tuple(row.get(key) for key in keys)
    if any(not isinstance(v, str) or not v or len(v) > 300 for v in identity):
        raise ValueError("stable telemetry identity is required")
    ts = row.get("ts")
    if not _number(ts) or ts < 0:
        raise ValueError("invalid sample timestamp")
    state = row.get("state")
    if state not in ("generating", "prefill", "idle", "loaded", "unloaded", "loading", "unloading", "queued", "offline", "unavailable", "error"):
        raise ValueError("invalid sample state")
    role = row.get("role", "engineering")
    if role not in ("engineering", "infrastructure"):
        raise ValueError("invalid inference role")
    tps = row.get("tps")
    if tps is not None and (not _number(tps) or tps < 0):
        raise ValueError("invalid TPS")
    if state in ("offline", "unavailable", "error") and tps is not None:
        raise ValueError("unavailable measurement cannot be zero or active")
    delta = row.get("output_delta")
    if delta is not None and (type(delta) is not int or delta < 0):
        raise ValueError("invalid accepted output-token delta")
    counts = (row.get("active_requests"), row.get("queued_requests"))
    if any(v is not None and (type(v) is not int or v < 0) for v in counts):
        raise ValueError("invalid request count")
    return (*identity, round(ts * 1000), state, role, tps, delta, *counts)


class FleetStore:
    """One writer, WAL readers, idempotent samples, and bounded retention.

    `ingest` accepts batches from the existing pollers; no thread or service is
    started here. Call `prune` approximately hourly from the sidecar scheduler.
    """

    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False, timeout=2)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA busy_timeout=2000")
        self.db.executescript(SCHEMA)
        self.lock = threading.RLock()

    def close(self):
        with self.lock:
            self.db.close()

    def ingest(self, rows):
        values = [_clean(row) for row in rows]
        if not values:
            return 0
        with self.lock, self.db:
            self.db.executemany(
                "INSERT OR IGNORE INTO sample VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", values)
        return len(values)

    def compact(self, now=None):
        """Finalize completed buckets; call about once per minute and before pruning.

        The previous completed bucket is rebuilt to absorb delayed samples. Older
        buckets are immutable after the next compaction; late data remains in raw
        history but must not silently alter archived aggregates.
        """
        now = time.time() if now is None else now
        with self.lock, self.db:
            for resolution in (60, 300):
                complete = int(now // resolution) - 1
                high = self.db.execute(
                    "SELECT MAX(bucket) FROM rollup WHERE resolution=?", (resolution,)).fetchone()[0]
                minimum = self.db.execute("SELECT MIN(ts_ms) FROM sample").fetchone()[0]
                if minimum is None:
                    continue
                first = max(int(minimum // (resolution * 1000)),
                            complete - int(RAW_SECONDS // resolution),
                            high if high is not None else 0)
                buckets = self.db.execute("""
                  SELECT DISTINCT ts_ms / ? FROM sample WHERE ts_ms>=? AND ts_ms<?
                """, (resolution * 1000, first * resolution * 1000,
                      (complete + 1) * resolution * 1000)).fetchall()
                for (bucket,) in buckets:
                    self._rebuild(resolution, bucket)

    def _rebuild(self, resolution, bucket):
        self.db.execute("DELETE FROM rollup WHERE resolution=? AND bucket=?", (resolution, bucket))
        lo, hi = bucket * resolution * 1000, (bucket + 1) * resolution * 1000
        self.db.execute("""
          INSERT INTO rollup
          SELECT ?, ?, host, device, lane, model, config, session, role,
                 COUNT(*), COUNT(tps),
                 CASE WHEN COUNT(output_delta)=0 THEN NULL ELSE SUM(output_delta) END,
                 COALESCE(SUM(tps), 0), MAX(tps)
          FROM sample WHERE ts_ms>=? AND ts_ms<?
          GROUP BY host, device, lane, model, config, session, role
        """, (resolution, bucket, lo, hi))

    def prune(self, now=None):
        now = time.time() if now is None else now
        self.compact(now)
        with self.lock, self.db:
            self.db.execute("DELETE FROM sample WHERE ts_ms<?", (round((now - RAW_SECONDS) * 1000),))
            self.db.execute("DELETE FROM rollup WHERE resolution=60 AND bucket<?",
                            (int((now - MINUTE_SECONDS) // 60),))
            self.db.execute("DELETE FROM rollup WHERE resolution=300 AND bucket<?",
                            (int((now - FIVE_MIN_SECONDS) // 300),))

    def history(self, start, end, resolution=0):
        if not (_number(start) and _number(end) and 0 <= start < end):
            raise ValueError("invalid time window")
        with self.lock:
            if resolution == 0:
                rows = self.db.execute("""
                  SELECT host,device,lane,model,config,session,ts_ms,state,role,tps,output_delta,
                         active_requests,queued_requests FROM sample
                  WHERE ts_ms>=? AND ts_ms<? ORDER BY ts_ms,lane
                """, (round(start*1000), round(end*1000))).fetchall()
                return [dict(zip(("host","device","lane","model","config","session","ts_ms","state","role","tps","output_delta","active_requests","queued_requests"), row)) for row in rows]
            if resolution not in (60, 300):
                raise ValueError("invalid resolution")
            rows = self.db.execute("""
              SELECT host,device,lane,model,config,session,role,bucket,samples,valid_samples,
                     token_count,tps_sum,tps_peak FROM rollup
              WHERE resolution=? AND bucket>=? AND bucket<? ORDER BY bucket,lane
            """, (resolution, int(start // resolution), int(math.ceil(end / resolution)))).fetchall()
            return [dict(zip(("host","device","lane","model","config","session","role","bucket","samples","valid_samples","token_count","tps_sum","tps_peak"), row)) for row in rows]

    def summary(self, start, end, now=None, freshness=3.0, configured_lanes=None):
        """Fleet wall-clock throughput from actual accepted output-token deltas.

        Current TPS requires temporally aligned fresh lane measurements; missing
        lanes lower coverage and are excluded rather than treated as zero.
        Peak is a 1-second sum across unique physical lanes, not sum of peaks.
        """
        now = time.time() if now is None else now
        rows = self.history(start, end)
        by_lane = {}
        by_second = {}
        tokens = 0
        engineering_tokens = 0
        count_known = 0
        for row in rows:
            lane = (row["host"], row["device"], row["lane"])
            ts = row["ts_ms"] / 1000
            if lane not in by_lane or row["ts_ms"] > by_lane[lane]["ts_ms"]:
                by_lane[lane] = row
            if row["output_delta"] is not None:
                tokens += row["output_delta"]
                if row["role"] == "engineering":
                    engineering_tokens += row["output_delta"]
                count_known += 1
            # One physical lane contributes at most one rate in a second.
            if row["tps"] is not None:
                key = (int(ts), lane)
                if key not in by_second or row["ts_ms"] > by_second[key][0]:
                    by_second[key] = (row["ts_ms"], row["tps"])
        seconds = {}
        for (second, _), (_, rate) in by_second.items():
            seconds[second] = seconds.get(second, 0) + rate
        fresh = [r for r in by_lane.values() if 0 <= now-r["ts_ms"]/1000 <= freshness and r["tps"] is not None]
        engineering = [r for r in fresh if r["role"] == "engineering"]
        if configured_lanes is None:
            coverage = None
        else:
            configured = set(configured_lanes)
            reporting = {(r["host"], r["device"], r["lane"]) for r in fresh}
            coverage = len(reporting & configured) / len(configured) if configured else None
        return {
            "current_tps": sum(r["tps"] for r in fresh) if fresh else None,
            "current_engineering_tps": sum(r["tps"] for r in engineering) if engineering else None,
            "effective_wall_tps": tokens / (end-start) if count_known else None,
            "engineering_effective_wall_tps": engineering_tokens / (end-start) if count_known else None,
            "peak_aligned_tps": max(seconds.values()) if seconds else None,
            "output_tokens": tokens if count_known else None,
            "engineering_output_tokens": engineering_tokens if count_known else None,
            "lanes_reporting": len(fresh),
            "lanes_seen": len(by_lane),
            "coverage": coverage,
            "incomplete_data": coverage is None or coverage < 1 or count_known == 0,
            "count_samples": count_known,
            "active_requests": sum(r["active_requests"] or 0 for r in fresh),
            "queued_requests": sum(r["queued_requests"] or 0 for r in fresh),
        }
