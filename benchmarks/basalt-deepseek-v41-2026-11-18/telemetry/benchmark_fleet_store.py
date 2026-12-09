"""Reproducible file-backed 24-hour store latency probe; no production files touched."""
import json
import os
import tempfile
import time

from fleet_store import FleetStore


def rss_kib():
    with open("/proc/self/status", encoding="ascii") as status:
        for line in status:
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    return None


def main():
    temporary = tempfile.TemporaryDirectory(prefix="fleet-store-benchmark-")
    db = os.path.join(temporary.name, "fleet.sqlite")
    store = FleetStore(db)
    base = 1_700_000_000
    batch = []
    inserted = 0
    rss_progress = {}
    started = time.perf_counter()
    for second in range(0, 86400, 2):
        for device in range(4):
            batch.append({"host": "h", "device": f"GPU-{device}", "lane": f"lane-{device}",
                          "model": "m", "config": "c", "session": "s", "ts": base+second,
                          "state": "generating", "role": "engineering", "tps": 10.0,
                          "output_delta": 20, "active_requests": 1, "queued_requests": None})
            if len(batch) >= 1000:
                inserted += store.ingest(batch)
                batch.clear()
                if inserted in (1000, 10000, 100000):
                    rss_progress[str(inserted)] = rss_kib()
    if batch:
        inserted += store.ingest(batch)
    insert_seconds = time.perf_counter()-started
    rss_after_insert = rss_kib()
    timings = {}
    for window in (60, 300, 900, 3600, 21600, 86400):
        began = time.perf_counter()
        result = store.summary(base+86400-window, base+86400, now=base+86399)
        timings[str(window)] = {"cold_ms": round(1000*(time.perf_counter()-began), 2),
                                "rss_kib": rss_kib(),
                                "tokens": result["output_tokens"],
                                "peak_tps": result["peak_aligned_tps"]}
    store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    print(json.dumps({"rows": inserted, "insert_seconds": round(insert_seconds, 2),
                      "db_mib": round(os.path.getsize(db)/1048576, 2),
                      "rss_after_insert_kib": rss_after_insert,
                      "rss_progress_kib": rss_progress,
                      "rss_kib": rss_kib(),
                      "summary": timings}, sort_keys=True))
    store.close()
    temporary.cleanup()


if __name__ == "__main__":
    main()
