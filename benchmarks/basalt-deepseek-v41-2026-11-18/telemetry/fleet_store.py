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
  PRIMARY KEY(host, device, lane, model, config, session, ts_ms)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS sample_window ON sample(ts_ms, lane);
CREATE INDEX IF NOT EXISTS sample_identity ON sample(lane, model, config, ts_ms);
CREATE UNIQUE INDEX IF NOT EXISTS sample_one_lane_per_instant ON sample(host, lane, ts_ms);
CREATE TABLE IF NOT EXISTS second_lane (
 bucket INTEGER NOT NULL, host TEXT NOT NULL, device TEXT NOT NULL,
 lane TEXT NOT NULL, role TEXT NOT NULL, ts_ms INTEGER NOT NULL,
 tps REAL, token_count INTEGER NOT NULL DEFAULT 0,
 count_samples INTEGER NOT NULL DEFAULT 0,
 valid_samples INTEGER NOT NULL DEFAULT 0,
 active_requests INTEGER, queued_requests INTEGER,
 PRIMARY KEY(bucket, host, lane)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS second_lane_time ON second_lane(bucket);
CREATE INDEX IF NOT EXISTS second_lane_identity ON second_lane(host,device,lane,bucket);
CREATE TRIGGER IF NOT EXISTS sample_to_second AFTER INSERT ON sample BEGIN
 INSERT INTO second_lane VALUES (
   CAST(NEW.ts_ms / 1000 AS INTEGER),NEW.host,NEW.device,NEW.lane,NEW.role,
   NEW.ts_ms,NEW.tps,COALESCE(NEW.output_delta,0),
   CASE WHEN NEW.output_delta IS NULL THEN 0 ELSE 1 END,
   CASE WHEN NEW.tps IS NULL THEN 0 ELSE 1 END,
   NEW.active_requests,NEW.queued_requests)
 ON CONFLICT(bucket,host,lane) DO UPDATE SET
   device=CASE WHEN excluded.ts_ms>=second_lane.ts_ms THEN excluded.device ELSE second_lane.device END,
   role=CASE WHEN excluded.ts_ms>=second_lane.ts_ms THEN excluded.role ELSE second_lane.role END,
   ts_ms=MAX(second_lane.ts_ms,excluded.ts_ms),
   tps=CASE WHEN excluded.ts_ms>=second_lane.ts_ms THEN excluded.tps ELSE second_lane.tps END,
   token_count=second_lane.token_count+excluded.token_count,
   count_samples=second_lane.count_samples+excluded.count_samples,
   valid_samples=second_lane.valid_samples+excluded.valid_samples,
   active_requests=CASE WHEN excluded.ts_ms>=second_lane.ts_ms THEN excluded.active_requests ELSE second_lane.active_requests END,
   queued_requests=CASE WHEN excluded.ts_ms>=second_lane.ts_ms THEN excluded.queued_requests ELSE second_lane.queued_requests END;
END;
CREATE TABLE IF NOT EXISTS rollup (
  resolution INTEGER NOT NULL, bucket INTEGER NOT NULL,
  host TEXT NOT NULL, device TEXT NOT NULL, lane TEXT NOT NULL,
  model TEXT NOT NULL, config TEXT NOT NULL, session TEXT NOT NULL,
  role TEXT NOT NULL,
  samples INTEGER NOT NULL, valid_samples INTEGER NOT NULL,
  token_count INTEGER, tps_sum REAL NOT NULL, tps_peak REAL,
  PRIMARY KEY(resolution, bucket, host, device, lane, model, config, session)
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
        self._ensure_rollup_key()
        self.lock = threading.RLock()
        self._summary_cache = {}

    def _ensure_rollup_key(self):
        key = [r[1] for r in sorted(self.db.execute("PRAGMA table_info(rollup)"), key=lambda r: r[5]) if r[5]]
        expected = ["resolution","bucket","host","device","lane","model","config","session"]
        if key == expected:
            return
        # Preserve draft-era history when opening a database with the original
        # key, which omitted host/device and collided on device replacement.
        self.db.execute("DROP TABLE IF EXISTS rollup_v2")
        with self.db:
            self.db.execute("""
              CREATE TABLE rollup_v2 (
                resolution INTEGER NOT NULL,bucket INTEGER NOT NULL,
                host TEXT NOT NULL,device TEXT NOT NULL,lane TEXT NOT NULL,
                model TEXT NOT NULL,config TEXT NOT NULL,session TEXT NOT NULL,
                role TEXT NOT NULL,samples INTEGER NOT NULL,valid_samples INTEGER NOT NULL,
                token_count INTEGER,tps_sum REAL NOT NULL,tps_peak REAL,
                PRIMARY KEY(resolution,bucket,host,device,lane,model,config,session)
              ) WITHOUT ROWID
            """)
            self.db.execute("INSERT INTO rollup_v2 SELECT * FROM rollup")
            self.db.execute("DROP TABLE rollup")
            self.db.execute("ALTER TABLE rollup_v2 RENAME TO rollup")
            self.db.execute("CREATE INDEX rollup_window ON rollup(resolution,bucket,lane)")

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
            self._summary_cache.clear()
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
            self.db.execute("DELETE FROM second_lane WHERE bucket<?", (int((now - RAW_SECONDS) // 1),))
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
            # During normal operation only the current and just-closed buckets
            # need raw fallback. After maintenance lag, start after the most
            # recently committed bucket so the entire raw retention is not
            # scanned on every dashboard refresh.
            newest = self.db.execute("SELECT MAX(bucket) FROM rollup WHERE resolution=?",
                                     (resolution,)).fetchone()[0]
            recent_start = (int(end // resolution) - 1) * resolution
            edge_start = max(start, min(recent_start,
                                        (newest + 1) * resolution if newest is not None else start))
            edge = self.db.execute("""
              WITH raw AS MATERIALIZED (
              SELECT host,device,lane,model,config,session,role,
                     CAST(ts_ms / ? AS INTEGER) AS bucket,COUNT(*),COUNT(tps),
                     CASE WHEN COUNT(output_delta)=0 THEN NULL ELSE SUM(output_delta) END,
                     COALESCE(SUM(tps),0),MAX(tps)
              FROM sample WHERE ts_ms>=? AND ts_ms<?
              GROUP BY bucket,host,device,lane,model,config,session,role)
              SELECT * FROM raw AS s WHERE NOT EXISTS (
                SELECT 1 FROM rollup AS r WHERE r.resolution=?
                  AND r.bucket=s.bucket AND r.host=s.host AND r.device=s.device
                  AND r.lane=s.lane AND r.model=s.model AND r.config=s.config
                  AND r.session=s.session)
            """, (resolution * 1000, round(edge_start * 1000), round(end * 1000),
                  resolution)).fetchall()
            fields = ("host","device","lane","model","config","session","role","bucket",
                      "samples","valid_samples","token_count","tps_sum","tps_peak")
            return [dict(zip(fields, row)) for row in sorted(rows + edge, key=lambda row: (row[7], row[2]))]

    def summary(self, start, end, now=None, freshness=3.0, configured_lanes=None):
        """Fleet wall-clock throughput from actual accepted output-token deltas.

        Current TPS requires temporally aligned fresh lane measurements; missing
        lanes lower coverage and are excluded rather than treated as zero.
        Peak is a 1-second sum across unique physical lanes, not sum of peaks.
        """
        now = time.time() if now is None else now
        if not (0 <= start < end and math.isfinite(now)):
            raise ValueError("invalid summary window")
        lo, hi = round(start * 1000), round(end * 1000)
        refresh_s = 1
        cache_key = (int(end - start), int(end // refresh_s))
        with self.lock:
            # Historical aggregation is SQL-only and cached briefly. Live current
            # rates are queried separately on every call from the last few seconds.
            cached = self._summary_cache.get(cache_key)
            if cached and time.monotonic() - cached[0] < refresh_s:
                totals, peak, seen, window_reporting = cached[1]
            else:
                first_full, last_full = math.ceil(start), math.floor(end)
                if first_full >= last_full:
                    totals = self.db.execute("""
                      SELECT COUNT(output_delta),SUM(output_delta),
                             SUM(CASE WHEN role='engineering' THEN output_delta END)
                      FROM sample WHERE ts_ms>=? AND ts_ms<?
                    """, (lo, hi)).fetchone()
                else:
                    bulk = self.db.execute("""
                      SELECT SUM(count_samples),SUM(token_count),
                             SUM(CASE WHEN role='engineering' THEN token_count END)
                      FROM second_lane WHERE bucket>=? AND bucket<?
                    """, (first_full, last_full)).fetchone()
                    before = self.db.execute("""
                      SELECT COUNT(output_delta),SUM(output_delta),
                             SUM(CASE WHEN role='engineering' THEN output_delta END)
                      FROM sample WHERE ts_ms>=? AND ts_ms<?
                    """, (lo, first_full * 1000)).fetchone()
                    after = self.db.execute("""
                      SELECT COUNT(output_delta),SUM(output_delta),
                             SUM(CASE WHEN role='engineering' THEN output_delta END)
                      FROM sample WHERE ts_ms>=? AND ts_ms<?
                    """, (last_full * 1000, hi)).fetchone()
                    totals = tuple(sum((part[i] or 0) for part in (bulk,before,after)) for i in range(3))
                peak_full = self.db.execute("""
                  SELECT MAX(total) FROM (
                    SELECT bucket,SUM(tps) AS total FROM second_lane
                    WHERE bucket>=? AND bucket<? AND tps IS NOT NULL
                    GROUP BY bucket)
                """, (first_full, last_full)).fetchone()[0]
                has_edge = lo < min(hi, first_full * 1000) or max(lo, last_full * 1000) < hi
                peak_edge = None
                if has_edge:
                    peak_edge = self.db.execute("""
                      SELECT MAX(total) FROM (
                        SELECT sec,SUM(tps) AS total FROM (
                          SELECT CAST(ts_ms/1000 AS INTEGER) AS sec,tps,
                            ROW_NUMBER() OVER (
                              PARTITION BY CAST(ts_ms/1000 AS INTEGER),host,lane
                              ORDER BY ts_ms DESC) AS rn
                          FROM sample WHERE (ts_ms>=? AND ts_ms<?)
                            OR (ts_ms>=? AND ts_ms<?))
                        WHERE rn=1 AND tps IS NOT NULL GROUP BY sec)
                    """, (lo, min(hi, first_full * 1000),
                          max(lo, last_full * 1000), hi)).fetchone()[0]
                peak = max((p for p in (peak_full, peak_edge) if p is not None), default=None)
                window_reporting = self.db.execute("""
                  SELECT host,device,lane,COUNT(*) FROM second_lane INDEXED BY second_lane_identity
                  WHERE bucket>=? AND bucket<? AND valid_samples>0
                  GROUP BY host,device,lane
                """, (first_full, last_full)).fetchall()
                edge_reporting = self.db.execute("""
                  SELECT host,device,lane,COUNT(DISTINCT CAST(ts_ms/1000 AS INTEGER))
                  FROM sample WHERE tps IS NOT NULL AND
                    ((ts_ms>=? AND ts_ms<?) OR (ts_ms>=? AND ts_ms<?))
                  GROUP BY host,device,lane
                """, (lo, min(hi, first_full * 1000),
                      max(lo, last_full * 1000), hi)).fetchall() if has_edge else []
                by_identity = {}
                for host,device,lane,count in (*window_reporting,*edge_reporting):
                    key = (host,device,lane)
                    by_identity[key] = by_identity.get(key,0) + count
                window_reporting = [(h,d,l,c) for (h,d,l),c in by_identity.items()]
                seen = len(window_reporting)
                self._summary_cache = {cache_key: (time.monotonic(),
                                        (totals, peak, seen, window_reporting))}
            fresh_rows = self.db.execute("""
              SELECT host,device,lane,role,tps,active_requests,queued_requests FROM (
                SELECT host,device,lane,role,tps,active_requests,queued_requests,
                       ROW_NUMBER() OVER (PARTITION BY host,lane ORDER BY ts_ms DESC) AS rn
                FROM sample WHERE ts_ms>=? AND ts_ms<=?) WHERE rn=1
            """, (round((now - freshness) * 1000), round(now * 1000))).fetchall()
        fresh = [r for r in fresh_rows if r[4] is not None]
        engineering = [r for r in fresh if r[3] == "engineering"]
        active_known = [r[5] for r in fresh_rows if r[5] is not None]
        queued_known = [r[6] for r in fresh_rows if r[6] is not None]
        count_known, tokens, engineering_tokens = totals
        if tokens and peak == 0:
            # A request may finish between polls. Zero sampled TPS cannot be
            # presented as a measured peak when decoded tokens were observed.
            peak = None
        configured = set(configured_lanes) if configured_lanes is not None else None
        if configured_lanes is None:
            coverage = None
        else:
            reporting = {(r[0], r[1], r[2]) for r in fresh}
            coverage = len(reporting & configured) / len(configured) if configured else None
        # Coverage of an interval requires each configured lane to have at least
        # one valid measurement in every wall-clock second; the current snapshot
        # alone cannot establish that history was complete.
        total_lane_seconds = max(1, math.ceil(end) - math.floor(start)) * len(configured) if configured else None
        window_reporting_count = sum(r[3] for r in window_reporting if tuple(r[:3]) in configured) if configured else 0
        window_coverage = (window_reporting_count / total_lane_seconds) if total_lane_seconds else None
        return {
            "current_tps": sum(r[4] for r in fresh) if fresh else None,
            "current_engineering_tps": sum(r[4] for r in engineering) if engineering else None,
            "effective_wall_tps": tokens / (end-start) if count_known else None,
            "engineering_effective_wall_tps": (engineering_tokens or 0) / (end-start) if count_known else None,
            "peak_aligned_tps": peak,
            "output_tokens": tokens if count_known else None,
            "engineering_output_tokens": (engineering_tokens or 0) if count_known else None,
            "lanes_reporting": len(fresh),
            "lanes_seen": seen,
            "coverage": coverage,
            "window_coverage": window_coverage,
            "incomplete_data": coverage is None or coverage < 1 or window_coverage is None or window_coverage < 1 or count_known == 0,
            "count_samples": count_known,
            "active_requests": sum(active_known) if active_known else None,
            "active_requests_partial": len(active_known) < len(fresh_rows) or coverage is not None and coverage < 1,
            "queued_requests": sum(queued_known) if queued_known else None,
            "queued_requests_partial": len(queued_known) < len(fresh_rows) or coverage is not None and coverage < 1,
        }
