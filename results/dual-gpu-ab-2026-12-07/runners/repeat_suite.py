"""Repeat a suite N times against one lane and aggregate, because n=1 proves nothing.

Usage:
  python3 repeat_suite.py --port 18999 --model gsq-iq3s-candidate \
      --suite realworld --reps 5 --out /tmp/repeat_iq3s.jsonl
"""
import argparse
import collections
import json
import statistics
import subprocess
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DUALGPU = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/dualgpu"


def run_suite(suite, port, model, label, out):
    if suite == "realworld":
        cmd = [sys.executable, f"{DUALGPU}/realworld/rw_runner.py", "--port", str(port),
               "--model", model, "--label", label,
               "--suite", f"{DUALGPU}/realworld/realworld_suite_v2.json", "--out", out]
    else:
        cmd = [sys.executable, f"{DUALGPU}/suite_runner.py", "--port", str(port),
               "--model", model, "--label", label, "--out", out]
    r = subprocess.run(cmd, cwd=DUALGPU, capture_output=True, text=True)
    return r.stdout + r.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--suite", choices=["frozen", "realworld"], default="realworld")
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    if os.path.exists(a.out):
        os.remove(a.out)

    for i in range(1, a.reps + 1):
        log = run_suite(a.suite, a.port, a.model, f"rep{i}", a.out)
        summary = [l for l in log.splitlines() if l.startswith("SUMMARY")]
        print(f"  rep {i}: {summary[0] if summary else 'no summary'}")

    recs = [json.loads(l) for l in open(a.out)]
    by_case = collections.defaultdict(list)
    for r in recs:
        by_case[r["case"]].append(r)

    print(f"\n{'case':24} {'pass rate':>12} {'ct median':>10} {'n':>3}")
    tot_pass = tot_n = 0
    for case, rs in sorted(by_case.items()):
        passed = sum(r.get("passed") or 0 for r in rs)
        n = sum(r.get("n") or 0 for r in rs)
        cts = [r.get("completion_tokens") for r in rs if r.get("completion_tokens")]
        rate = f"{100.0*passed/n:.0f}%" if n else "n/a"
        tot_pass += passed
        tot_n += n
        print(f"{case:24} {rate:>12} {str(round(statistics.median(cts))) if cts else '-':>10} {len(rs):>3}")

    # An assertion-level rate is meaningful; a "cases ok" rate is not, because a case that is
    # 3/3 vs 2/3 looks identical to one that is 1/1 vs 0/1.
    print(f"\nassertions: {tot_pass}/{tot_n} = {100.0*tot_pass/tot_n:.1f}% over {a.reps} reps")


if __name__ == "__main__":
    main()
