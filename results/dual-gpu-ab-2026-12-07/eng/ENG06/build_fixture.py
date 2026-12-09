#!/usr/bin/env python3
"""Build the ENG06 fixture: a small journal with known-good expected numbers.

Every expected value in the hidden test is computed from these integers by the test itself, so the
acceptance does not depend on the candidate's own arithmetic. The numbers are chosen so each known
defect changes the answer:

  * failures carry wall_ms 99999, so including them in a latency distribution is visible;
  * lanes and workloads have different distributions, so pooling them changes p50;
  * the journal stops at 17:22 inside a window that runs to 19:56, so span (1.4 h) and coverage
    (0.35 of the declared 4 h) are different numbers;
  * n=4 and n=2 groups make nearest-rank and interpolated quantiles disagree.
"""
import json
import os
from datetime import datetime, timedelta, timezone

BASE = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/eng/ENG06"
ET = timezone(timedelta(hours=-5))
START = datetime(2026, 12, 7, 15, 56, tzinfo=ET)


def ts(minutes):
    return (START + timedelta(minutes=minutes)).timestamp()


ROWS = [
    # GPU0 / code: four samples, p50 nearest-rank = 2nd = 2000
    *[{"kind": "req", "lane": "GPU0", "workload": "code", "ok": True, "ts": ts(2 + i),
       "wall_ms": w} for i, w in enumerate([1000, 2000, 3000, 4000])],
    # GPU0 / tools: two samples, p50 nearest-rank = 1st = 500
    *[{"kind": "req", "lane": "GPU0", "workload": "tools", "ok": True, "ts": ts(6 + i),
       "wall_ms": w} for i, w in enumerate([500, 1500])],
    # GPU1 / code: three samples, p50 nearest-rank = 2nd = 5000
    *[{"kind": "req", "lane": "GPU1", "workload": "code", "ok": True, "ts": ts(9 + i),
       "wall_ms": w} for i, w in enumerate([4000, 5000, 6000])],
    # GPU1 / tools: one sample
    {"kind": "req", "lane": "GPU1", "workload": "tools", "ok": True, "ts": ts(13), "wall_ms": 900},
    # three failures, deliberately huge wall times: excluded from latency, counted separately
    *[{"kind": "req", "lane": "GPU0", "workload": "code", "ok": False, "ts": ts(20 + i),
       "wall_ms": 99999} for i in range(3)],
    # non-request rows must be ignored entirely
    {"kind": "telemetry", "ts": ts(30), "rss_mib": 9000},
    {"kind": "identity", "ts": ts(31), "sha": "abc"},
    # last request at 17:22 -> 86 minutes after start, so coverage is 86/240 = 0.3583...
    {"kind": "req", "lane": "GPU1", "workload": "code", "ok": True, "ts": ts(86), "wall_ms": 5500},
]


def main():
    os.makedirs(os.path.join(BASE, "fixture"), exist_ok=True)
    os.makedirs(os.path.join(BASE, "hidden"), exist_ok=True)
    jp = os.path.join(BASE, "fixture", "journal.jsonl")
    with open(jp, "w") as f:
        for r in ROWS:
            f.write(json.dumps(r) + "\n")

    manifest = {
        "declared_window": {
            "start": START.isoformat(),
            "end": (START + timedelta(hours=4)).isoformat(),
        },
        "note": "window is 4 h; the journal covers the first 86 minutes, so coverage must be 0.3583",
        "journal": jp,
    }
    json.dump(manifest, open(os.path.join(BASE, "fixture", "manifest.json"), "w"), indent=1)

    # the delivered file: the real pre-fix analyser from this repository's history
    import subprocess
    old = subprocess.run(
        ["git", "-C", "/home/joe/LLM-Setup", "show",
         "605385f^:results/dual-gpu-ab-2026-12-07/runners/analyse_endurance.py"],
        capture_output=True, text=True).stdout
    assert old, "could not recover the pre-fix analyser from git history"
    open(os.path.join(BASE, "analyse_endurance.py"), "w").write(old)
    print(f"wrote {jp}: {len(ROWS)} rows")
    print(f"wrote delivered analyser: {len(old.splitlines())} lines (real pre-fix version at 605385f^)")


if __name__ == "__main__":
    main()
