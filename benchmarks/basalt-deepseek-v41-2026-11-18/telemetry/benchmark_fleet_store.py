"""Reproducible in-memory 24-hour store latency probe; no production files touched."""
import json
import resource
import time

from fleet_store import FleetStore


def main():
    store = FleetStore(":memory:")
    base = 1_700_000_000
    batch = []
    inserted = 0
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
    if batch:
        inserted += store.ingest(batch)
    insert_seconds = time.perf_counter()-started
    timings = {}
    for window in (60, 300, 900, 3600, 21600, 86400):
        began = time.perf_counter()
        result = store.summary(base+86400-window, base+86400, now=base+86399)
        timings[str(window)] = {"cold_ms": round(1000*(time.perf_counter()-began), 2),
                                "tokens": result["output_tokens"],
                                "peak_tps": result["peak_aligned_tps"]}
    print(json.dumps({"rows": inserted, "insert_seconds": round(insert_seconds, 2),
                      "rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      "summary": timings}, sort_keys=True))


if __name__ == "__main__":
    main()
