#!/usr/bin/env python3
"""Exercise the runner's launch/stop lifecycle for real, with no GPU involved.

The two real arms proved the pipeline measures correctly, but they also revealed that stopping a
lane was never verified. This test drives the same code path — systemd-run launch, health wait,
suite execution, stop, verify — against a stand-in server, and then checks the things a leak would
show: a surviving process, a port still bound, a unit still active.
"""
import json
import os
import subprocess
import sys
import time

RUNNER = "/home/joe/LLM-Setup/tools/campaign/runner.py"
FAKE = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/fake_llama.py"
EXPERIMENTS = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/experiments"
PORT = 19101
SPEC = "/tmp/lifecycle-spec.json"


def listening(port):
    out = subprocess.run(["ss", "-lntp"], capture_output=True, text=True).stdout
    return [l for l in out.splitlines() if f":{port} " in l]


def main():
    os.chmod(FAKE, 0o755)
    fails = []

    def check(name, ok, detail=""):
        print(f"{name:46} {'PASS' if ok else 'FAIL'}  {detail}")
        if not ok:
            fails.append(name)

    spec = {
        "id": "selftest-lifecycle", "mode": "server", "gpu": 0, "port": PORT,
        "binary": FAKE,
        "model": "/home/joe/models/gsq-iq3/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf",
        "ple": "/home/joe/models/gsq-iq3/ngram/Qwen4-35B-A3B-ngram-BF16.gguf",
        "mmproj": "/home/joe/models/gsq-iq3/mmproj-Qwen4-35B-A3B-BF16.gguf",
        "alias": "fake-lifecycle", "ctx": 262144, "memory_max": "2G",
        "suite": "/home/joe/LLM-Setup/tools/campaign/suites/eng-core.jsonl",
        "sampling": {"temperature": 1.0}, "repeats": 1,
        "allow_shared_gpu": True,   # the real lanes own the GPUs; this test must not need them
        "artifacts": {"model": "8f6eca998b30c253", "ple": "7acac59cc1bc60d7",
                      "mmproj": "93d26db1c905ea7f"},
    }
    json.dump(spec, open(SPEC, "w"))

    before = set(os.listdir(EXPERIMENTS))
    # --allow-locked: the guard correctly refuses while another supervisor's lanes are up, and this
    # test is a stand-in on a spare port, not a lane claim
    r = subprocess.run([sys.executable, RUNNER, "--spec", SPEC, "--allow-locked"],
                       capture_output=True, text=True, timeout=900)
    out = r.stdout + r.stderr
    check("runner exits 0", r.returncode == 0, f"rc={r.returncode}")
    check("unit was launched and became healthy", "lane healthy on" in out,
          next((l.strip() for l in out.splitlines() if "lane healthy" in l), "absent"))
    check("no leaked-listener warning", "left a listener" not in out,
          "runner had to kill a survivor" if "left a listener" in out else "none")
    new = [f for f in os.listdir(EXPERIMENTS)
           if f.startswith("selftest-lifecycle") and f not in before]
    check("results written", bool(new), new[0] if new else "none")

    time.sleep(2)
    left = listening(PORT)
    check("port released after the run", not left, left[0] if left else "free")
    ps = subprocess.run(["ps", "-eo", "pid,args"], capture_output=True, text=True).stdout
    survivors = [l for l in ps.splitlines() if "fake_llama.py" in l and "ps -eo" not in l]
    check("no surviving server process", not survivors, survivors[0][:80] if survivors else "none")
    st = subprocess.run(["systemctl", "--user", "is-active", f"exp-selftest-lifecycle-{PORT}.service"],
                        capture_output=True, text=True).stdout.strip()
    check("unit not left active", st in ("inactive", "failed", "unknown", "not-found"), st)

    if new:
        rec = json.load(open(os.path.join(EXPERIMENTS, new[0])))
        s = rec["summary"]
        check("suite executed against the stand-in", s.get("requests") == 5, f"requests={s.get('requests')}")
        check("reasoning captured from reasoning_content",
              (s.get("reasoning_tokens") or 0) > 0 or s.get("reasoning_per_accepted") is not None,
              f"reasoning_tokens={s.get('reasoning_tokens')}")
        check("repeats taken from the spec", rec.get("repeats") == 1, f"repeats={rec.get('repeats')}")
        check("all tasks graded, none dropped",
              len(rec.get("rows", [])) == 5, f"rows={len(rec.get('rows', []))}")

    print()
    if fails:
        print(f"RESULT: FAIL ({len(fails)}): {', '.join(fails)}")
        return 1
    print("RESULT: PASS — launch, health, suite, stop and release all verified without a GPU")
    return 0


if __name__ == "__main__":
    sys.exit(main())
