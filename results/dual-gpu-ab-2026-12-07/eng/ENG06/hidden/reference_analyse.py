#!/usr/bin/env python3
"""Reference implementation for ENG06 — what a correct fix looks like.

Kept for validating the hidden suite and as the answer key; not shown to a worker.
"""
import argparse
import json
import math
from datetime import datetime


def nearest_rank(vals, p):
    v = sorted(vals)
    if not v:
        return None
    return v[max(1, math.ceil(p * len(v))) - 1]


def analyse(journal, manifest):
    rows = []
    for line in open(journal):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("kind") == "req":
            rows.append(r)

    lanes = {}
    for r in rows:
        l = str(r.get("lane", "unknown"))
        w = str(r.get("workload", "unknown"))
        g = lanes.setdefault(l, {}).setdefault(w, {"wall": [], "failures": 0})
        if r.get("ok"):
            if isinstance(r.get("wall_ms"), (int, float)):
                g["wall"].append(float(r["wall_ms"]))
        else:
            g["failures"] += 1

    out_lanes = {}
    for l, works in lanes.items():
        out_lanes[l] = {}
        for w, g in works.items():
            out_lanes[l][w] = {
                "n": len(g["wall"]),
                "failures": g["failures"],
                "p50_wall_ms": nearest_rank(g["wall"], 0.5),
            }

    win = (manifest or {}).get("declared_window") or {}
    coverage = None
    if win.get("start") and win.get("end") and rows:
        start = datetime.fromisoformat(win["start"])
        end = datetime.fromisoformat(win["end"])
        declared_s = (end - start).total_seconds()
        ts = [r["ts"] for r in rows if isinstance(r.get("ts"), (int, float))]
        if declared_s > 0 and ts:
            coverage = round((max(ts) - min(ts)) / declared_s, 4)

    return {
        "source": journal,
        "window": {
            "declared_start_utc": win.get("start"),
            "declared_end_utc": win.get("end"),
            "coverage_fraction": coverage,
        },
        "lanes": out_lanes,
        "p50_method": "nearest_rank",
        "requests": len(rows),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("journal", nargs="?")
    ap.add_argument("--json", dest="json_path")
    ap.add_argument("--manifest")
    a = ap.parse_args()
    journal = a.json_path or a.journal
    manifest = json.load(open(a.manifest)) if a.manifest else {}
    print(json.dumps(analyse(journal, manifest), indent=1))


if __name__ == "__main__":
    main()
