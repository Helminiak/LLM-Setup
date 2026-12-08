#!/usr/bin/env python3
"""Two arms, one suite, run at the same time: each must be graded on its own answer.

This is the regression test for the defect that produced the withdrawn n=24 baseline. Both arms
graded into .../campaign/<task-id>, so one arm could overwrite the other's model_output.txt between
the write and the check and acceptance was decided on the wrong arm's answer — silently. The stored
output re-graded 8/8 while the run recorded 1/4, which is what exposed it.

Two stub servers answer the same prompts differently: 19100 correctly, 19101 with a HALF_UP
implementation that must fail every check. Both runners share task ids and the suite, so if grading
directories are not isolated the correct answers leak into the wrong arm (or the wrong ones into the
correct arm) and the counts below stop holding.
"""
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ENG05 = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/eng/ENG05"
RUNNER = "/home/joe/LLM-Setup/tools/campaign/runner.py"
EXPERIMENTS = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/experiments"
SUITE = "/home/joe/LLM-Setup/tools/campaign/suites/eng-core.jsonl"
RUNS = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/campaign/runs"

REFERENCE = open(os.path.join(ENG05, "hidden/reference_ledger.py")).read()
BAD = """
from decimal import Decimal, ROUND_HALF_UP
def round_half_even(value, places):
    q = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(q, rounding=ROUND_HALF_UP))
class Ledger:
    pass
def canonical(records):
    import json
    return json.dumps(records, sort_keys=True)
"""


def answer(prompt, good):
    p = prompt.lower()
    if not good:
        return "```python" + BAD + "```", "stop"
    if "streaming trade ledger" in p or "class ledger" in p:
        return "```python\n" + REFERENCE + "\n```", "stop"
    if "round_half_even" in p:
        return "```python" + '''
from decimal import Decimal, ROUND_HALF_EVEN
def round_half_even(value, places):
    q = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(q, rounding=ROUND_HALF_EVEN))
''' + "```", "stop"
    if "canonical(records)" in p:
        return "```python" + '''
import hashlib, json
def canonical(records):
    lines = [json.dumps({k: r[k] for k in sorted(r)}, separators=(",", ":"), ensure_ascii=False)
             for r in records]
    return hashlib.sha256("\\n".join(lines).encode()).hexdigest()
''' + "```", "stop"
    if "incident log" in p:
        return "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 06:12:44Z\n", "stop"
    return "no answer", "stop"


def make_handler(good):
    class H(BaseHTTPRequestHandler):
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
                self._json({"model_alias": "stub",
                            "default_generation_settings": {"n_ctx": 262144}})
            else:
                self._json({"error": "not found"}, 404)

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            req = json.loads(self.rfile.read(n) or b"{}")
            text, finish = answer(req["messages"][0]["content"], good)
            ct = len(text.split())
            self._json({"choices": [{"message": {"content": text}, "finish_reason": finish}],
                        "usage": {"completion_tokens": ct,
                                  "completion_tokens_details": {"reasoning_tokens": max(0, ct // 4)}},
                        "timings": {"prompt_ms": 100.0, "predicted_per_second": 40.0,
                                    "prompt_per_second": 800.0}})
    return H


def main():
    fails = []

    def check(name, ok, detail=""):
        print(f"{name:52} {'PASS' if ok else 'FAIL'}  {detail}")
        if not ok:
            fails.append(name)

    servers = []
    for port, good in ((19100, True), (19101, False)):
        srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(good))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        servers.append(srv)
    time.sleep(0.5)

    base = {"mode": "request", "gpu": 0, "binary": "/bin/true", "alias": "stub", "ctx": 262144,
            "suite": SUITE, "sampling": {"temperature": 1.0},
            "model": "/home/joe/models/gsq-iq3/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf",
            "ple": "/home/joe/models/gsq-iq3/ngram/Qwen4-35B-A3B-ngram-BF16.gguf",
            "mmproj": "/home/joe/models/gsq-iq3/mmproj-Qwen4-35B-A3B-BF16.gguf",
            "artifacts": {"model": "8f6eca998b30c253", "ple": "7acac59cc1bc60d7",
                          "mmproj": "93d26db1c905ea7f"}}
    procs = []
    for arm, port in (("selftest-conc-good", 19100), ("selftest-conc-bad", 19101)):
        sp = f"/tmp/{arm}.json"
        json.dump(dict(base, id=arm, port=port), open(sp, "w"))
        procs.append((arm, subprocess.Popen(
            [sys.executable, RUNNER, "--spec", sp, "--endpoint", f"http://127.0.0.1:{port}",
             "--mode", "request", "--repeats", "1", "--allow-locked"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)))
    outs = {arm: p.communicate(timeout=900)[0] for arm, p in procs}

    check("both arms complete", all(p.returncode == 0 for _, p in procs),
          " ".join(f"{a}:rc={p.returncode}" for a, p in procs))

    recs = {}
    for arm in ("selftest-conc-good", "selftest-conc-bad"):
        hits = sorted((f for f in os.listdir(EXPERIMENTS) if f.startswith(arm)), reverse=True)
        recs[arm] = json.load(open(os.path.join(EXPERIMENTS, hits[0]))) if hits else {}
        if not hits:
            print(outs[arm][-400:])

    good = recs["selftest-conc-good"].get("summary", {})
    bad = recs["selftest-conc-bad"].get("summary", {})
    check("correct arm accepted the reference answers", (good.get("accepted") or 0) >= 3,
          f"accepted={good.get('accepted')}")
    check("wrong arm accepted nothing", bad.get("accepted") == 0, f"accepted={bad.get('accepted')}")

    # the structural property: distinct grading roots per arm
    # rows for tasks without a check legitimately carry no workdir; only compare real paths
    roots = {a: {r.get("workdir") for r in recs[a].get("rows", [])} - {None} for a in recs}
    sample = sorted(roots.get("selftest-conc-good") or [])
    check("grading directories are per-arm",
          all(w and "selftest-conc-good" in w for w in sample) and bool(sample),
          sample[0] if sample else "no workdir recorded")
    overlap = (roots.get("selftest-conc-good") or set()) & (roots.get("selftest-conc-bad") or set())
    check("arms share no grading directory", not overlap,
          f"{len(overlap)} shared: {sorted(overlap)[:2]}")

    # and no arm may have graded into the legacy shared path
    legacy = [r.get("workdir") for a in roots for r in recs[a].get("rows", [])
              if r.get("workdir") and "/runs/" not in r.get("workdir", "")]
    check("no run used a legacy shared workdir", not legacy, f"{legacy[:2]}")

    for s in servers:
        s.shutdown()
    print()
    if fails:
        print(f"RESULT: FAIL ({len(fails)}): {', '.join(fails)}")
        return 1
    print("RESULT: PASS - concurrent arms are graded on their own answers")
    return 0


if __name__ == "__main__":
    sys.exit(main())
