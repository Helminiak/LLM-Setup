#!/usr/bin/env python3
"""Validate the eng-core suite: the graders must discriminate, and each prompt must name the
surface its hidden suite actually exercises.

Why this exists: the campaign scored `eng05-fresh` 0/4 on all eight arms and `longctx-retrieval`
between 1/4 and 4/4. Both were suite defects, not model differences —

  * `eng05-fresh` promised "the implementation below" and asked the model to find a defect in code
    that the prompt did not contain, while telling it to implement the module from scratch; it also
    never named the six result keys the hidden suite reads.
  * `longctx-retrieval` graded `FIRST_FAIL_UTC: 06:12:44Z` and rejected the equally correct
    `2026-11-30T06:12:44Z`, and graded `PEAK_SWAP_GIB: 25.7` while rejecting `25.7 GiB`.

This script fails if either defect returns, and if a grader stops discriminating a known-good
implementation from the known-defective one.

    python3 tools/campaign/checks/validate_eng_core.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SUITE = os.path.join(ROOT, "tools", "campaign", "suites", "eng-core.jsonl")
ENG05_HIDDEN_DIR = os.path.join(ROOT, "results", "dual-gpu-ab-2026-12-07", "eng", "ENG05", "hidden")
GRADE05 = os.path.join(HERE, "eng05_grade.py")
CHECK_TEXT = os.path.join(HERE, "check_text.py")

failures = []
notes = []


def fail(msg):
    failures.append(msg)


def ok(msg):
    notes.append(msg)


def load_suite():
    with open(SUITE) as f:
        return [json.loads(line) for line in f if line.strip()]


def grade_eng05(text):
    d = tempfile.mkdtemp(prefix="val_eng05_")
    with open(os.path.join(d, "model_output.txt"), "w") as f:
        f.write(text)
    p = subprocess.run([sys.executable, GRADE05, d], capture_output=True, text=True, timeout=420)
    out = p.stdout + p.stderr
    m = re.search(r"GRADE: (\d+)/(\d+)", out)
    return p.returncode, (int(m.group(1)), int(m.group(2))) if m else None, out


def check_text_grader(body, regexes):
    d = tempfile.mkdtemp(prefix="val_text_")
    with open(os.path.join(d, "model_output.txt"), "w") as f:
        f.write(body)
    args = [sys.executable, CHECK_TEXT, d]
    for r in regexes:
        args += ["--regex", r]
    p = subprocess.run(args, capture_output=True, text=True, timeout=120)
    return p.returncode


def main():
    tasks = {t["id"]: t for t in load_suite()}

    # 1. Suite integrity.
    if len(tasks) != 6:
        fail(f"suite has {len(tasks)} tasks, expected 6")
    for tid, t in tasks.items():
        for key in ("prompt", "check", "max_tokens", "category"):
            if key not in t:
                fail(f"{tid}: missing {key}")

    # 2. eng05 grader must discriminate reference (28/28) from the delivered defect (below full).
    ref = open(os.path.join(ENG05_HIDDEN_DIR, "reference_ledger.py")).read()
    deliv = open(os.path.join(ENG05_HIDDEN_DIR, "delivered_ledger.py")).read()
    rc_ref, score_ref, out_ref = grade_eng05("```python\n" + ref + "\n```")
    rc_bad, score_bad, out_bad = grade_eng05("```python\n" + deliv + "\n```")
    if rc_ref != 0 or score_ref != (28, 28):
        fail(f"eng05 grader refuses the reference implementation: rc={rc_ref} score={score_ref}")
    else:
        ok("eng05 grader: reference 28/28 accepted")
    if rc_bad == 0 or not score_bad or score_bad[0] >= 28:
        fail(f"eng05 grader no longer rejects the delivered defect: rc={rc_bad} score={score_bad}")
    else:
        ok(f"eng05 grader: delivered defect rejected at {score_bad[0]}/{score_bad[1]}")

    # 3. eng05-fresh must not promise code it does not contain, and must name the surface the
    #    hidden suite reads. Every result key and the two method names must appear in the prompt.
    fresh = tasks["eng05-fresh"]["prompt"]
    if re.search(r"implementation below", fresh, re.I) or re.search(r"Find it, fix it", fresh):
        fail("eng05-fresh still refers to an implementation it does not include")
    else:
        ok("eng05-fresh: no dangling 'implementation below' instruction")
    for name in ("notional_cents", "volume", "vwap_cents", "only_buy_notional",
                 "only_sell_notional", "count", "add(", "window("):
        if name not in fresh:
            fail(f"eng05-fresh prompt does not name required surface: {name}")
    if bare := re.search(r"Implement this module from scratch", fresh, re.I):
        ok("eng05-fresh: from-scratch instruction present")

    # 4. The hidden suite must read only keys the prompt names.
    hidden = open(os.path.join(ENG05_HIDDEN_DIR, "test_ledger_hidden.py")).read()
    used = set(re.findall(r'r\["([a-z_]+)"\]', hidden))
    for k in sorted(used):
        if k not in fresh:
            fail(f"hidden suite reads r[{k!r}] but the prompt never names it")
    ok(f"hidden suite keys all named in prompt: {', '.join(sorted(used))}")

    # 5. longctx must accept every correct rendering of the same log value and still reject wrong
    #    values. Parse the regexes out of the suite's own check command.
    cmd = tasks["longctx-retrieval"]["check"]["cmd"]
    regexes = re.findall(r"--regex '([^']+)'", cmd)
    if len(regexes) != 3:
        fail(f"longctx check does not carry three regexes: {regexes}")
    correct = {
        "short form (as originally graded)":
            "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 06:12:44Z",
        "full ISO date":
            "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 2026-11-30T06:12:44Z",
        "full date and unit":
            "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 25.7 GiB\nFIRST_FAIL_UTC: 2026-11-30T06:12:44Z",
    }
    wrong = {
        "wrong time": "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 06:12:00Z",
        "wrong peak": "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 19.3\nFIRST_FAIL_UTC: 2026-11-30T06:12:44Z",
        "wrong lease": "LEASE: absent\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 2026-11-30T06:12:44Z",
        "wrong value inside prose": "The answers are:\nLEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 19.3\n"
                                   "FIRST_FAIL_UTC: 06:12:44Z\n",
    }
    for label, body in correct.items():
        if check_text_grader(body, regexes) != 0:
            fail(f"longctx rejects a correct answer ({label})")
    for label, body in wrong.items():
        if check_text_grader(body, regexes) == 0:
            fail(f"longctx accepts a wrong answer ({label})")
    if not any("longctx" in f for f in failures):
        ok(f"longctx: accepts {len(correct)} correct renderings, rejects {len(wrong)} wrong ones")

    for n in notes:
        print("ok   " + n)
    for f in failures:
        print("FAIL " + f)
    print(f"\n{len(notes)} checks passed, {len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
