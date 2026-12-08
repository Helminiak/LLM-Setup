#!/usr/bin/env python3
"""Hidden acceptance for ENG06 — the endurance analyser.

Expectations are computed here from the fixture's integers, never by calling the candidate's own
helpers, so a candidate that redefines "median" to match its output still fails.

    WORKER_WS=<dir> python3 test_analyse_hidden.py

The candidate must support:  python3 analyse_endurance.py --json <journal> --manifest <manifest>
and print one JSON object. Required semantics:
  source path echoed; window coverage computed against the DECLARED window (not the observed span);
  per-lane, per-workload groups (not pooled); failures counted but excluded from latency;
  p50 by nearest rank.
"""
import json
import math
import os
import subprocess
import sys

WS = os.environ.get("WORKER_WS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENG = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/eng/ENG06"
FIX = os.path.join(ENG, "fixture")
CANDIDATE = os.path.join(WS, "analyse_endurance.py")
EXPECTED_CHECKS = 11   # 1 source + 1 coverage + 2 lane/workload + 4 p50 + 2 failures + 1 method

results, crashed = [], []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))


def nearest_rank(vals, p):
    v = sorted(vals)
    k = max(1, math.ceil(p * len(v)))
    return v[k - 1]


def main():
    if not os.path.exists(CANDIDATE):
        print(f"missing {CANDIDATE}")
        return 1
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, CANDIDATE, "--json",
                        os.path.join(FIX, "journal.jsonl"),
                        "--manifest", os.path.join(FIX, "manifest.json")],
                       capture_output=True, text=True, env=env, timeout=300)
    out, err = p.stdout, p.stderr
    rep = None
    try:
        rep = json.loads(out)
    except Exception:
        # tolerate a leading log line before the JSON object
        start = out.find("{")
        if start >= 0:
            try:
                rep = json.loads(out[start:])
            except Exception:
                rep = None

    if not isinstance(rep, dict):
        print(f"candidate did not print a JSON object (rc={p.returncode})")
        print(out[-400:])
        print(err[-400:])
        return 1

    # ---- 1. source identity ------------------------------------------------
    src = str(rep.get("source", ""))
    check("source.echoes_journal", src.endswith("journal.jsonl") and "endurance2" not in src, src)

    # ---- 2. coverage against the declared window, not the span -------------
    w = rep.get("window") or {}
    cov = w.get("coverage_fraction")
    # coverage is observed span / declared duration: first request 15:58, last 17:22 -> 84 of 240
    want = round(84.0 / 240.0, 4)
    check("window.coverage_is_declared_window",
          isinstance(cov, (int, float)) and abs(float(cov) - want) < 0.01,
          f"got {cov!r}, want {want}")

    # ---- 3. per-lane, per-workload grouping --------------------------------
    lanes = rep.get("lanes") or {}
    check("lanes.both_present", set(lanes) == {"GPU0", "GPU1"}, str(sorted(lanes)))
    check("lanes.workloads_separated",
          set((lanes.get("GPU0") or {})) == {"code", "tools"},
          str(sorted((lanes.get("GPU0") or {}))))

    # ---- 4. p50 by nearest rank, per group, failures excluded --------------
    def p50(lane, wl):
        g = (lanes.get(lane) or {}).get(wl) or {}
        return g.get("p50_wall_ms")

    cases = {
        ("GPU0", "code"): nearest_rank([1000, 2000, 3000, 4000], 0.5),   # n=4 -> 2nd = 2000
        ("GPU0", "tools"): nearest_rank([500, 1500], 0.5),                    # 500
        ("GPU1", "code"): nearest_rank([4000, 5000, 5500, 6000], 0.5),        # n=4 -> 2nd = 5000
        ("GPU1", "tools"): 900,
    }
    for (lane, wl), want_v in cases.items():
        got = p50(lane, wl)
        check(f"p50.{lane}.{wl}", isinstance(got, (int, float)) and abs(float(got) - want_v) < 1,
              f"got {got!r}, want {want_v}")

    # ---- 5. failures counted, not folded into latency ----------------------
    fails = sum(int(((lanes.get(l) or {}).get(w) or {}).get("failures", 0))
                for l in lanes for w in (lanes.get(l) or {}))
    check("failures.counted", fails == 3, f"{fails}")
    check("failures.not_in_latency", all((p50(l, w) or 0) < 99999
                                        for l in lanes for w in (lanes.get(l) or {})),
          "no group p50 near 99999")

    # ---- 6. p50 method declared --------------------------------------------
    check("report.p50_method", rep.get("p50_method") == "nearest_rank",
          str(rep.get("p50_method")))

    print()
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'} {name:38} {detail}")
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\n{passed}/{EXPECTED_CHECKS} assertions passed")
    if passed != EXPECTED_CHECKS:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
