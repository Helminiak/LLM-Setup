#!/usr/bin/env python3
"""Exercise the whole measurement pipeline without a GPU and without touching a frozen lane.

A stub server on 127.0.0.1:19100 speaks the subset of the llama.cpp API the runner uses:
/health, /props, /v1/chat/completions with timings and usage. Its answers are chosen per task so
the run has a known outcome: ENG05 tasks get the reference implementation (must be accepted), the
numeric task gets a HALF-UP implementation (must be rejected), the serialization task gets json
defaults (rejected), retrieval gets a wrong number (rejected). One task is made to truncate.

Then it asserts what the campaign depends on: results are written, the summary arithmetic is right,
rejections are recorded as rejections, truncation is counted, and compare.py ranks two runs and
keeps incomparable ones out.
"""
import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

from selftest_support import ENG, TOOLS, Harness

ENG05 = str(ENG / "ENG05")
RUNNER = str(TOOLS / "runner.py")
COMPARE = str(TOOLS / "compare.py")
PORT = 19100

REFERENCE = open(os.path.join(ENG05, "hidden/reference_ledger.py")).read()
NUM_HALF_UP = """
from decimal import Decimal, ROUND_HALF_UP
def round_half_even(value, places):
    q = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(q, rounding=ROUND_HALF_UP))
"""
SER_DEFAULT = """
import json
def canonical(records):
    return json.dumps(records, sort_keys=True)
"""
WRONG_TEXT = "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 19.3\nFIRST_FAIL_UTC: 06:12:44Z\n"


def answer_for(prompt):
    p = prompt.lower()
    if "streaming trade ledger" in p or "class ledger" in p:
        return "```python\n" + REFERENCE + "\n```", "stop"
    if "round_half_even" in p:
        return "```python" + NUM_HALF_UP + "```", "stop"
    if "canonical(records)" in p:
        return "```python" + SER_DEFAULT + "```", "stop"
    if "incident log" in p:
        return WRONG_TEXT, "length"        # deliberately truncated as well as wrong
    return "no answer", "stop"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._json({"status": "ok"})
        elif self.path == "/props":
            self._json({"model_alias": "stub", "default_generation_settings": {"n_ctx": 262144}})
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        req = json.loads(self.rfile.read(n) or b"{}")
        prompt = req["messages"][0]["content"]
        text, finish = answer_for(prompt)
        ct = len(text.split())
        self._json({
            "choices": [{"message": {"content": text}, "finish_reason": finish}],
            "usage": {"completion_tokens": ct,
                      "completion_tokens_details": {"reasoning_tokens": max(0, ct // 4)}},
            "timings": {"prompt_ms": 120.0, "predicted_per_second": 40.0,
                        "prompt_per_second": 800.0},
        })


def run(harness):
    EXPERIMENTS = str(harness.state)
    harness.serve(PORT, Handler)
    fails = []

    def check(name, ok, detail=""):
        print(f"{name:44} {'PASS' if ok else 'FAIL'}  {detail}")
        if not ok:
            fails.append(name)

    # request-mode run against the stub; --allow-locked because the interval is still running and
    # this test must not need the lock to be gone
    spec = {
        "id": "selftest-stub-run", "mode": "request", "gpu": 0, "port": PORT,
        "binary": "/bin/true", **harness.artifacts,
        "alias": "stub", "ctx": 262144, "suite": str(TOOLS / "suites/eng-core.jsonl"),
        "sampling": {"temperature": 1.0},
    }
    sp = str(harness.path / "spec.json")
    json.dump(spec, open(sp, "w"))

    before = set(os.listdir(EXPERIMENTS)) if os.path.exists(EXPERIMENTS) else set()
    r = subprocess.run([sys.executable, RUNNER, "--spec", sp, "--endpoint",
                        f"http://127.0.0.1:{PORT}", "--mode", "request", "--repeats", "1",
                        "--allow-locked"], capture_output=True, text=True, timeout=900, env=harness.env)
    out = r.stdout + r.stderr
    check("runner completes", r.returncode == 0, f"rc={r.returncode}")
    new = [f for f in os.listdir(EXPERIMENTS) if f.startswith("selftest-stub-run") and f not in before]
    check("results file written", bool(new), new[0] if new else out[-200:])
    if not new:
        print(out[-2000:])
        return 1
    rec = json.load(open(os.path.join(EXPERIMENTS, new[0])))
    s = rec.get("summary") or {}
    rows = {x["id"]: x for x in rec.get("rows", [])}

    check("accepted count is 2 (both eng05)", s.get("accepted") == 2, f"accepted={s.get('accepted')}")
    check("rejections recorded, not dropped",
          sum(1 for x in rows.values() if x.get("accepted") is False) == 4,
          f"{sum(1 for x in rows.values() if x.get('accepted') is False)} rejected")
    check("first-pass rate reflects 2/5", s.get("first_pass_rate") == 0.4,
          f"{s.get('first_pass_rate')}")
    check("truncation counted", s.get("truncations") == 1, f"trunc={s.get('truncations')}")
    check("reasoning tokens captured", (s.get("reasoning_tokens") or 0) > 0,
          f"{s.get('reasoning_tokens')}")
    graded = [x for x in rows.values() if x.get("ok")
              and x.get("outcome") != "infra_invalid" and x.get("accepted") is not None]
    decided = [x for x in graded if not x.get("truncated")]
    accepted = [x for x in graded if x.get("accepted")]
    check("six current-suite tasks graded", len(rows) == len(graded) == 6, str(len(graded)))
    check("only both ENG05 references accepted",
          {x["id"] for x in accepted} == {"eng05-fix", "eng05-fresh"})
    check("acceptance population is 2 of 6", len(accepted) == 2 and len(graded) == 6)
    check("first-pass denominator excludes truncation",
          len(decided) == s.get("attempted_acceptance") == s.get("decided_attempts") == 5
          and s.get("first_pass_rate") == s.get("first_pass_of_decided") == 0.4)
    check("truncation denominator includes all graded",
          sum(bool(x.get("truncated")) for x in graded) == 1
          and s.get("truncated_rate") == round(1 / 6, 4))
    elapsed = s.get("elapsed_s") or 0
    check("accepted/hour uses run elapsed incl grading",
          elapsed > 0 and s.get("accepted_per_hour") == round(2 * 3600 / elapsed, 2)
          and elapsed >= sum(x["wall_ms"] for x in graded) / 1000)
    check("no infrastructure or unchecked attempts",
          s.get("infra_invalid") == s.get("unchecked") == 0)
    for row in accepted:
        wd = Path(row["workdir"])
        check(f"{row['id']} candidate is per task/repeat",
              wd == harness.runs / "selftest-stub-run" / row["id"] / "rep0"
              and (wd / "ledger.py").read_text().strip() == REFERENCE.strip())
    check("check output kept for rejects", all(x.get("check_rc") is not None
                                              for x in rows.values() if x.get("check") is not None
                                              or x.get("accepted") is not None),
          "per-task rc present")
    check("errors zero", s.get("errors") == 0, f"errors={s.get('errors')}")

    # compare.py must rank these and must not mix in an incomparable run
    r2 = subprocess.run([sys.executable, COMPARE,
                         "--pattern", "selftest-*"], capture_output=True, text=True, env=harness.env)
    check("compare.py ranks the run", "selftest-stub-run" in r2.stdout, r2.stdout.splitlines()[0] if r2.stdout else "")
    # genuinely incomparable: two repeats instead of one, so the metric means something different.
    # A different artifact is NOT incomparable — that is the treatment this campaign measures.
    bad = json.loads(json.dumps(rec))
    bad["spec"] = dict(rec["spec"], artifacts={"model": "deadbeefdeadbeef",
                                               "ple": "deadbeefdeadbeef",
                                               "mmproj": "deadbeefdeadbeef"})
    bad["repeats"] = 2
    bad["summary"] = dict(rec["summary"], arm="selftest-incomparable")
    json.dump(bad, open(os.path.join(EXPERIMENTS, "selftest-incomparable.json"), "w"))
    r3 = subprocess.run([sys.executable, COMPARE,
                         "--pattern", "selftest-*"], capture_output=True, text=True, env=harness.env)
    check("compare.py excludes a different-repeat run",
          "excluded from ranking" in r3.stdout and "selftest-incomparable" in r3.stdout,
          "listed separately" if "excluded" in r3.stdout else r3.stdout[-160:])
    # and the treatment case must stay IN the ranking: two arms differing only in artifact
    both = [rec, dict(json.loads(json.dumps(rec)),
                      spec=dict(rec["spec"], artifacts={"model": "deadbeefdeadbeef",
                                                        "ple": "deadbeefdeadbeef",
                                                        "mmproj": "deadbeefdeadbeef"}),
                      summary=dict(rec["summary"], arm="selftest-other-artifact"))]
    for x in both:
        json.dump(x, open(os.path.join(EXPERIMENTS, f"{x['summary']['arm']}.json"), "w"))
    r4 = subprocess.run([sys.executable, COMPARE,
                         "--pattern", "selftest-*.json"], capture_output=True, text=True, env=harness.env)
    ranked = r4.stdout.split("excluded from ranking")[0]
    check("compare.py ranks arms that differ only in artifact",
          r4.returncode == 0 and "selftest-stub-run" in ranked
          and "selftest-other-artifact" in ranked,
          r4.stdout.splitlines()[0] if r4.stdout else r4.stderr[-160:])

    print()
    if fails:
        print(f"RESULT: FAIL ({len(fails)}): {', '.join(fails)}")
        return 1
    print("RESULT: PASS — pipeline measures, grades, counts and ranks correctly against a stub")
    return 0


def main():
    with Harness() as harness:
        return run(harness)


if __name__ == "__main__":
    sys.exit(main())
