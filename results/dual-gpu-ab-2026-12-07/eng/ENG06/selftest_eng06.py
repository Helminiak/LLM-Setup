#!/usr/bin/env python3
"""Prove the ENG06 acceptance discriminates before any score from it is trusted.

Reference must pass 11/11. Each mutant reproduces one of the real defects the delivered analyser had,
and each must fail — a suite that cannot tell them apart would be scoring nothing:

    span       coverage from the observed span over itself (always 1.0) instead of the declared window
    pooled     all lanes and workloads in one bucket, which changes every p50
    failures   failures folded into the latency distribution (wall_ms 99999)
    interp     interpolated percentile instead of nearest rank
"""
import json
import os
import shutil
import subprocess
import sys

ENG = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/eng/ENG06"
REF = os.path.join(ENG, "hidden/reference_analyse.py")
HIDDEN = os.path.join(ENG, "hidden/test_analyse_hidden.py")
WS = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/eng06"

MUTANTS = {
    "span": ('''            coverage = round((max(ts) - min(ts)) / declared_s, 4)''',
             '''            coverage = 1.0 if ts else None'''),
    "pooled": ('''        l = str(r.get("lane", "unknown"))
        w = str(r.get("workload", "unknown"))''',
               '''        l = "pooled"
        w = "pooled"'''),
    "failures": ('''        if r.get("ok"):
            if isinstance(r.get("wall_ms"), (int, float)):
                g["wall"].append(float(r["wall_ms"]))
        else:
            g["failures"] += 1''',
                 '''        if isinstance(r.get("wall_ms"), (int, float)):
            g["wall"].append(float(r["wall_ms"]))
        if not r.get("ok"):
            g["failures"] += 1'''),
    "interp": ('''    return v[max(1, math.ceil(p * len(v))) - 1]''',
               '''    return v[min(len(v) - 1, int(p * (len(v) - 1) + 0.5))]'''),
}


def run(candidate_text, label):
    d = os.path.join(WS, label)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    open(os.path.join(d, "analyse_endurance.py"), "w").write(candidate_text)
    p = subprocess.run([sys.executable, HIDDEN], capture_output=True, text=True,
                       env=dict(os.environ, WORKER_WS=d), timeout=300)
    tail = [l for l in (p.stdout + p.stderr).strip().splitlines() if "assertions passed" in l]
    return p.returncode, tail[-1] if tail else (p.stdout + p.stderr).strip()[-160:]


def main():
    ref = open(REF).read()
    fails = []

    rc, msg = run(ref, "reference")
    ok = rc == 0 and "11/11" in msg
    print(f"{'reference':<12} rc={rc} {msg}  {'ok' if ok else 'MISMATCH (should pass)'}")
    if not ok:
        fails.append("reference")

    for name, (old, new) in MUTANTS.items():
        assert old in ref, f"mutation anchor not found for {name}"
        rc, msg = run(ref.replace(old, new), name)
        bad = rc != 0
        print(f"{name:<12} rc={rc} {msg}  {'ok (rejected)' if bad else 'MISMATCH (should fail)'}")
        if not bad:
            fails.append(name)

    print()
    if fails:
        print(f"RESULT: FAIL — {', '.join(fails)}")
        return 1
    print(f"RESULT: PASS — reference 11/11, all {len(MUTANTS)} defect mutants rejected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
