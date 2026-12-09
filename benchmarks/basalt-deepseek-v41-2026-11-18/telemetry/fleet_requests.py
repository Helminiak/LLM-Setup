"""Durable, privacy-minimal request statistics from backend slot counters.

Only a confirmed idle slot or replacement task completes a request. Network loss
does not. Sampled decode rates are explicitly marked estimates, not native TPS.
"""
from __future__ import annotations

import math
import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS request_active (
 host TEXT NOT NULL, device TEXT NOT NULL, lane TEXT NOT NULL,
 model TEXT NOT NULL, config TEXT NOT NULL, session TEXT NOT NULL,
 slot TEXT NOT NULL, task TEXT NOT NULL,
 first_seen REAL NOT NULL, last_seen REAL NOT NULL,
 first_count INTEGER, last_count INTEGER,
 observed_tokens INTEGER NOT NULL DEFAULT 0,
 observed_decode_s REAL NOT NULL DEFAULT 0,
 saw_zero INTEGER NOT NULL DEFAULT 0,
 native_decode_s REAL,
 PRIMARY KEY(host,device,lane,model,config,session,slot)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS request_completed (
 host TEXT NOT NULL, device TEXT NOT NULL, lane TEXT NOT NULL,
 model TEXT NOT NULL, config TEXT NOT NULL, session TEXT NOT NULL,
 task TEXT NOT NULL, finished REAL NOT NULL,
 generated_tokens INTEGER, observed_tokens INTEGER NOT NULL,
 decode_s REAL, average_tps REAL, basis TEXT NOT NULL, outcome TEXT NOT NULL,
 PRIMARY KEY(host,device,lane,model,config,session,task)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS request_last ON request_completed(host,device,lane,finished DESC);
"""
KEYS = ("host", "device", "lane", "model", "config", "session")


def _slot(row):
    if not isinstance(row, dict) or "id" not in row:
        raise ValueError("slot id required")
    slot = str(row["id"])
    if len(slot) > 128:
        raise ValueError("slot id too long")
    if "state" in row:
        state = row["state"]
        task = row.get("request_id", row.get("id_task"))
        count = row.get("generated")
    else:
        state = "idle" if row.get("is_processing") is False else "generating" if row.get("is_processing") is True else None
        task = row.get("id_task")
        token = row.get("next_token")
        count = token[0].get("n_decoded") if isinstance(token, list) and token and isinstance(token[0], dict) else None
    if state not in ("idle", "prefill", "decoding", "generating", "queued", "loading", "error"):
        raise ValueError("unknown slot state")
    if task is not None and (not isinstance(task, (str, int)) or len(str(task)) > 128):
        raise ValueError("invalid task id")
    if type(count) is not int or count < 0:
        count = None
    native = row.get("decode_duration_s")
    if not isinstance(native, (int, float)) or isinstance(native, bool) or not math.isfinite(native) or native <= 0:
        native = None
    return slot, state, str(task) if task is not None else None, count, native


class RequestTracker:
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

    def _complete(self, key, slot, now, outcome="completed", final_count=None):
        old = self.db.execute("""
          SELECT task,last_count,observed_tokens,observed_decode_s,saw_zero,native_decode_s
          FROM request_active WHERE host=? AND device=? AND lane=? AND model=? AND config=?
          AND session=? AND slot=?
        """, (*key, slot)).fetchone()
        if old is None:
            return
        task, count, observed, duration, saw_zero, native = old
        # A running-slot counter may omit final tokens. Only a confirmed final
        # counter from the idle sample can be an exact request total.
        generated = final_count if (saw_zero and type(final_count) is int and
                                    count is not None and final_count >= count) else None
        if native is not None and generated is not None:
            basis, decode_s, rate = "native", native, generated / native
        elif duration > 0 and observed > 0:
            basis, decode_s, rate = "sampled", duration, observed / duration
        else:
            basis, decode_s, rate = "unavailable", None, None
        self.db.execute("""
          INSERT OR IGNORE INTO request_completed VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (*key, task, now, generated, observed, decode_s, rate, basis, outcome))
        self.db.execute("""
          DELETE FROM request_active WHERE host=? AND device=? AND lane=? AND model=?
          AND config=? AND session=? AND slot=?
        """, (*key, slot))

    def observe(self, host, device, lane, model, config, session, slots, ts=None):
        """Consume a successful backend slot sample; return current lane stats.

        Pass `slots=None` on telemetry failure, preserving in-flight state. Empty
        lists are non-conclusive because some backends omit idle slots.
        """
        key = (host, device, lane, model, config, session)
        if any(not isinstance(v, str) or not v or len(v) > 300 for v in key):
            raise ValueError("stable identity required")
        now = time.time() if ts is None else ts
        if not isinstance(now, (int, float)) or not math.isfinite(now) or now < 0:
            raise ValueError("invalid timestamp")
        if slots is None or slots == []:
            return self.latest(*key)
        parsed = [_slot(row) for row in slots]
        with self.lock, self.db:
            for slot, state, task, count, native in parsed:
                old = self.db.execute("""
                  SELECT task,last_seen,last_count,observed_tokens,observed_decode_s,saw_zero,native_decode_s
                  FROM request_active WHERE host=? AND device=? AND lane=? AND model=?
                  AND config=? AND session=? AND slot=?
                """, (*key, slot)).fetchone()
                if old and (state in ("idle", "error") or task != old[0]):
                    outcome = "failed" if state == "error" else "completed" if state == "idle" else "unconfirmed"
                    self._complete(key, slot, now, outcome, count if state == "idle" else None)
                    old = None
                if state in ("idle", "error") or task is None:
                    continue
                if old is None:
                    self.db.execute("""
                      INSERT OR REPLACE INTO request_active VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """, (*key, slot, task, now, now, count, count, 0, 0.0,
                          int(count == 0), native))
                    continue
                _, last_seen, last_count, observed, duration, saw_zero, old_native = old
                if count is not None and last_count is not None and count < last_count:
                    # A reset under an unchanged task ID is discontinuity, never
                    # a negative token delta or a completed request.
                    self.db.execute("""
                      UPDATE request_active SET last_seen=?,first_count=?,last_count=?,
                        observed_tokens=0,observed_decode_s=0,saw_zero=?,native_decode_s=NULL
                      WHERE host=? AND device=? AND lane=? AND model=? AND config=?
                        AND session=? AND slot=?
                    """, (now, count, count, int(count == 0), *key, slot))
                    continue
                delta = count - last_count if count is not None and last_count is not None else 0
                elapsed = now - last_seen
                if state in ("generating", "decoding") and delta > 0 and 0 < elapsed <= 3:
                    observed += delta
                    duration += elapsed
                self.db.execute("""
                  UPDATE request_active SET last_seen=?,last_count=?,observed_tokens=?,
                    observed_decode_s=?,saw_zero=?,native_decode_s=?
                  WHERE host=? AND device=? AND lane=? AND model=? AND config=? AND session=? AND slot=?
                """, (now, count if count is not None else last_count, observed,
                      duration, int(saw_zero or count == 0), native or old_native, *key, slot))
        return self.latest(*key)

    def latest(self, host, device, lane, model, config, session):
        with self.lock:
            row = self.db.execute("""
              SELECT task,finished,generated_tokens,observed_tokens,decode_s,average_tps,basis,outcome
              FROM request_completed WHERE host=? AND device=? AND lane=? AND model=?
                AND config=? AND session=? AND outcome='completed' ORDER BY finished DESC LIMIT 1
            """, (host,device,lane,model,config,session)).fetchone()
            return dict(zip(("task","last_active","generated_tokens","observed_tokens",
                             "decode_s","last_run_average_tps","basis","outcome"), row)) if row else None

    def latest_config(self, host, device, lane, model, config):
        """Preserve a model/configuration's last run across server-session restarts."""
        with self.lock:
            row = self.db.execute("""
              SELECT task,finished,generated_tokens,observed_tokens,decode_s,average_tps,basis,outcome
              FROM request_completed WHERE host=? AND device=? AND lane=? AND model=?
                AND config=? AND outcome='completed' ORDER BY finished DESC LIMIT 1
            """, (host,device,lane,model,config)).fetchone()
            return dict(zip(("task","last_active","generated_tokens","observed_tokens",
                             "decode_s","last_run_average_tps","basis","outcome"), row)) if row else None

    def counts(self, host, device, lane, model, config, session):
        key = (host, device, lane, model, config, session)
        with self.lock:
            rows = self.db.execute("""
              SELECT outcome,COUNT(*) FROM request_completed
              WHERE host=? AND device=? AND lane=? AND model=? AND config=? AND session=?
              GROUP BY outcome
            """, key).fetchall()
            active = self.db.execute("""
              SELECT COUNT(*) FROM request_active WHERE host=? AND device=? AND lane=?
                AND model=? AND config=? AND session=?
            """, key).fetchone()[0]
        found = dict(rows)
        return {"completed": found.get("completed", 0), "failed": found.get("failed", 0),
                "unconfirmed": found.get("unconfirmed", 0), "active": active}

    def prune(self, now=None, days=30):
        now = time.time() if now is None else now
        with self.lock, self.db:
            self.db.execute("DELETE FROM request_active WHERE last_seen<?", (now - 86400,))
            self.db.execute("DELETE FROM request_completed WHERE finished<?", (now - days * 86400,))
