#!/usr/bin/env python3
"""Validate the eng-core suite through the same resolution path a re-measurement uses.

Two tasks in the frozen suite were unsound, and both were mistaken for model differences:

  * `eng05-fresh` kept the sentence "The implementation below is believed to work ... Find it, fix
    it" after the code block was removed, while also asking for a from-scratch implementation; and
    it never named the six result keys its hidden suite reads. All eight arms scored 0/4.
  * `longctx-retrieval` graded `FIRST_FAIL_UTC: 06:12:44Z` and rejected the equally correct
    `2026-11-30T06:12:44Z`, graded `PEAK_SWAP_GIB: 25.7` and rejected `25.7 GiB`, and accepted a
    contradictory answer whose later lines held wrong values. Arms swung 1/4 to 4/4 on formatting.

This validator runs every check through `tools/campaign/checkrun.py` — the module the runner itself
uses — so an absolute path or a stale grader cannot pass here while failing in a real run. It fails
if either defect returns, if a prompt drifts from the contract its hidden suite enforces, or if a
grader stops discriminating.

    python3 tools/campaign/checks/validate_eng_core.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "tools", "campaign"))
from checkrun import UnresolvedPath, check_env, resolve_workdir, run_check  # noqa: E402

SUITE = os.path.join(ROOT, "tools", "campaign", "suites", "eng-core.jsonl")
ENG05_HIDDEN_DIR = os.path.join(ROOT, "results", "dual-gpu-ab-2026-12-07", "eng", "ENG05", "hidden")

failures = []
notes = []


def fail(msg):
    failures.append(msg)


def ok(msg):
    notes.append(msg)


def load_suite():
    with open(SUITE) as f:
        return {t["id"]: t for t in (json.loads(line) for line in f if line.strip())}


def grade(tid, text):
    """Run a task's check exactly as the runner would, and return (rc, output)."""
    chk = dict(load_suite()[tid]["check"])
    p, _ = run_check(chk, text=text)
    return p.returncode, (p.stdout + p.stderr)


# --- prompt structure: the properties that made eng05-fresh unsound -------------------------------

ABSENT_CODE = re.compile(
    r"implementation below|code below|shown (?:below|next)|the following (?:code|implementation)"
    r"|find it, fix it|repair the code", re.I)
FROM_SCRATCH = re.compile(r"implement (?:it|this module) from scratch", re.I)


def prompt_defects(prompt):
    """Everything wrong with a from-scratch prompt, as a list (empty means acceptable)."""
    defects = []
    if ABSENT_CODE.search(prompt):
        defects.append("refers to code the prompt does not contain")
    # a fence followed by a newline and content is a code block; the phrase "in one ```python
    # block" in the output instruction is not
    if re.search(r"```(?:python|py)?[ \t]*\n", prompt):
        defects.append("contains a code block, so it is a repair task, not from-scratch")
    if not FROM_SCRATCH.search(prompt):
        defects.append("does not instruct a from-scratch implementation")
    for name in ("notional_cents", "volume", "vwap_cents", "only_buy_notional",
                 "only_sell_notional", "count", "add(", "window("):
        if name not in prompt:
            defects.append(f"does not name required surface: {name}")
    return defects


def main():
    tasks = load_suite()
    if len(tasks) != 6:
        fail(f"suite has {len(tasks)} tasks, expected 6")
    for tid, t in tasks.items():
        for key in ("prompt", "check", "max_tokens", "category"):
            if key not in t:
                fail(f"{tid}: missing {key}")
        cmd = t["check"]["cmd"]
        if "/home/joe" in cmd or "/home/joe" in t["check"].get("workdir", ""):
            fail(f"{tid}: check still hardcodes an absolute path: {cmd}")

    # 1. eng05 grader must still discriminate the reference from the delivered defect, through the
    #    suite's own command (not a local shortcut).
    ref = open(os.path.join(ENG05_HIDDEN_DIR, "reference_ledger.py")).read()
    deliv = open(os.path.join(ENG05_HIDDEN_DIR, "delivered_ledger.py")).read()
    rc_ref, out_ref = grade("eng05-fix", "```python\n" + ref + "\n```")
    rc_bad, out_bad = grade("eng05-fix", "```python\n" + deliv + "\n```")
    if rc_ref != 0 or "GRADE: 28/28" not in out_ref:
        fail(f"eng05 grader refuses the reference: rc={rc_ref} {out_ref.strip()[-160:]}")
    else:
        ok("eng05 grader: reference 28/28 accepted through the suite command")
    if rc_bad == 0:
        fail(f"eng05 grader no longer rejects the delivered defect: {out_bad.strip()[-160:]}")
    else:
        ok("eng05 grader: delivered defect rejected through the suite command")

    # 2. eng05-fresh must be a sound from-scratch task, and the checker must catch a regression.
    fresh = tasks["eng05-fresh"]["prompt"]
    defects = prompt_defects(fresh)
    if defects:
        for d in defects:
            fail(f"eng05-fresh prompt {d}")
    else:
        ok("eng05-fresh: from-scratch, no reference to absent code, full surface named")
    mutated = ABSENT_CODE.pattern and (
        fresh.replace("Implement it from scratch", "The implementation below is defective.")
    )
    if not prompt_defects(mutated):
        fail("prompt checker does not detect a reintroduced 'implementation below' regression")
    else:
        ok("prompt checker rejects a reintroduced 'implementation below' mutation")

    # 3. The hidden suite must read only keys the prompt names.
    hidden = open(os.path.join(ENG05_HIDDEN_DIR, "test_ledger_hidden.py")).read()
    used = sorted(set(re.findall(r'r\["([a-z_]+)"\]', hidden)))
    unnamed = [k for k in used if k not in fresh]
    if unnamed:
        fail(f"hidden suite reads keys the prompt never names: {unnamed}")
    else:
        ok("every hidden-suite key is named in the prompt: " + ", ".join(used))

    # 4. longctx: correct renderings pass, wrong or contradictory answers fail — through the suite.
    correct = {
        "clock time": "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 06:12:44Z",
        "full ISO date": "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 2026-11-30T06:12:44Z",
        "full date and unit": "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 25.7 GiB\nFIRST_FAIL_UTC: 2026-11-30T06:12:44Z",
        "reordered lines": "PEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 06:12:44Z\nLEASE: lz-7f3a2b",
    }
    wrong = {
        "wrong peak": "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 19.3\nFIRST_FAIL_UTC: 06:12:44Z",
        "wrong time": "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 06:12:00Z",
        "wrong lease": "LEASE: lz-7f3a2c\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 06:12:44Z",
        "absent for a present value": "LEASE: absent\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 06:12:44Z",
        "wrong date": "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 2026-11-29T06:12:44Z",
        "contradictory extra lines": "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 06:12:44Z\n"
                                     "LEASE: lz-7f3a2c\nPEAK_SWAP_GIB: 12.8\nFIRST_FAIL_UTC: 06:14Z",
        "duplicate label": "LEASE: lz-7f3a2b\nLEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 06:12:44Z",
        "prose instead of three lines": "The log shows lease lz-7f3a2b and a peak of 25.7 GiB.",
    }
    for label, body in correct.items():
        rc, out = grade("longctx-retrieval", body)
        if rc != 0:
            fail(f"longctx rejects a correct answer ({label}): {out.strip()[-120:]}")
    for label, body in wrong.items():
        rc, out = grade("longctx-retrieval", body)
        if rc == 0:
            fail(f"longctx accepts a wrong answer ({label})")
    if not any("longctx" in f for f in failures):
        ok(f"longctx: accepts {len(correct)} correct renderings (incl. reordered), "
           f"rejects {len(wrong)} wrong/contradictory ones")

    # 5. The resolution path must be proved, not assumed. A relocated env must be the env the check
    #    actually uses, nothing may be written inside the checkout, and an unset variable must raise
    #    instead of becoming a literal directory name.
    reloc = env_tmp()
    env = check_env({"CAMPAIGN_CHECKS": os.path.join(ROOT, "tools", "campaign", "checks"),
                     "CAMPAIGN_WORKDIR": reloc})
    expected_wd = os.path.join(reloc, "eng05-fix")
    p, wd = run_check(dict(tasks["eng05-fix"]["check"]), text="```python\n" + ref + "\n```", env=env)
    if p.returncode != 0:
        fail("re-running the eng05 check with an explicit relocated env failed: "
             + (p.stdout + p.stderr).strip()[-160:])
    elif os.path.realpath(wd) != os.path.realpath(expected_wd):
        fail(f"check ignored the passed env: wrote to {wd}, expected {expected_wd}")
    elif not os.path.exists(os.path.join(expected_wd, "ledger.py")):
        fail(f"check did not write its candidate under the relocated workdir {expected_wd}")
    elif os.path.exists(os.path.join(ROOT, "${CAMPAIGN_WORKDIR}")):
        fail("a literal ${CAMPAIGN_WORKDIR} directory was created in the checkout")
    else:
        ok("checks expand against the env they are given; nothing is written inside the checkout")
    # an unset variable must be an error, not a directory named after the variable
    bad_env = check_env({"CAMPAIGN_WORKDIR": ""})
    try:
        resolve_workdir(dict(tasks["eng05-fix"]["check"]), bad_env)
    except UnresolvedPath:
        ok("an unset CAMPAIGN_WORKDIR raises instead of creating a literal directory")
    else:
        fail("an unset CAMPAIGN_WORKDIR silently produced a workdir instead of raising")

    for n in notes:
        print("ok   " + n)
    for f in failures:
        print("FAIL " + f)
    print(f"\n{len(notes)} checks passed, {len(failures)} failed")
    return 1 if failures else 0


def env_tmp():
    import tempfile
    return tempfile.mkdtemp(prefix="val_env_")


if __name__ == "__main__":
    sys.exit(main())
