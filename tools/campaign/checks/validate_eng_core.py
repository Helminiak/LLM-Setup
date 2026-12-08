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
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "tools", "campaign"))
from checkrun import (RefusedPath, UnresolvedPath, check_env, checks_argv,  # noqa: E402
                      checks_dir, manifest as grader_manifest, resolve_workdir, run_check)

SUITE = os.path.join(ROOT, "tools", "campaign", "suites", "eng-core.jsonl")
ENG_DIR = os.path.join(ROOT, "results", "dual-gpu-ab-2026-12-07", "eng")
ENG05_HIDDEN_DIR = os.path.join(ENG_DIR, "ENG05", "hidden")
ENG05_TEST = os.path.join(ENG05_HIDDEN_DIR, "test_ledger_hidden.py")
MANIFEST = os.path.join(ENG_DIR, "HIDDEN-SUITES.sha256")

failures = []
notes = []


def fail(msg):
    failures.append(msg)


def ok(msg):
    notes.append(msg)


def load_suite():
    try:
        with open(SUITE) as f:
            return {t["id"]: t for t in (json.loads(line) for line in f if line.strip())}
    except OSError as e:
        print(f"REFUSED: cannot read {os.path.relpath(SUITE, ROOT)}: {e}")
        sys.exit(2)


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


def _committed_digest(relpath):
    """sha256 of the blob at HEAD:relpath, or None outside git."""
    r = subprocess.run(["git", "-C", ROOT, "show", f"HEAD:{relpath}"], capture_output=True,
                       env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
    return hashlib.sha256(r.stdout).hexdigest() if r.returncode == 0 else None


def _tree_snapshot():
    """Path -> sha256 for every file in the checkout.

    Content, not just paths: a review pass modified an existing grader while the path-only version
    reported "checkout unchanged". Directory-only changes, .git, writes outside ROOT and a file
    created and deleted between the two snapshots are still invisible — the claim below says only
    that no *persistent* file change happened inside the checkout, and says so.
    """
    snap = {}
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d != ".git"]
        for f in files:
            full = os.path.join(base, f)
            try:
                with open(full, "rb") as fh:
                    snap[full] = hashlib.sha256(fh.read()).hexdigest()
            except OSError:
                snap[full] = "unreadable"
    return snap


def verify_manifest():
    """Check every hidden file that is present against the committed hashes."""
    if not os.path.exists(MANIFEST):
        fail("HIDDEN-SUITES.sha256 is missing, so hidden-suite integrity cannot be checked")
        return {}
    manifest = {}
    try:
        with open(MANIFEST) as f:
            lines = f.readlines()
    except OSError as e:
        fail(f"cannot read {os.path.relpath(MANIFEST, ROOT)}: {e}")
        return {}
    for line in lines:
        if line.startswith("#") or not line.strip():
            continue
        digest, path = line.split(None, 1)
        manifest[path.strip()] = digest
    present = {p: d for p, d in manifest.items() if os.path.exists(os.path.join(ROOT, p))}
    def digest(p):
        try:
            with open(os.path.join(ROOT, p), "rb") as f:
                return hashlib.sha256(f.read()).hexdigest()
        except OSError:
            return "unreadable"
    bad = [p for p, d in present.items() if digest(p) != d]
    for path in bad:
        fail(f"hidden suite file does not match HIDDEN-SUITES.sha256: {path}")
    if not bad:
        ok(f"hidden-suite manifest: {len(present)}/{len(manifest)} files present, all matching")
    return manifest


def main(argv=None):
    # A checkout without the hidden test sources can only be partly validated (16 of 19 checks).
    # --require-hidden makes that state a failure, so a green exit never stands in for grading sign-off.
    require_hidden = "--require-hidden" in (argv if argv is not None else sys.argv[1:])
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

    # 0. Hidden suites: verify what is present against the manifest. The test sources are not in
    #    main, so their absence is reported and the grading checks below are skipped, not failed.
    manifest = verify_manifest()
    # "complete" means every hidden TEST source the manifest lists, not just ENG05's: a copy missing
    # ENG06's suite while ENG05's is present used to report full validation.
    missing_tests = [p for p in manifest
                     if os.path.basename(p).startswith("test_") and not os.path.exists(os.path.join(ROOT, p))]
    have_hidden = not missing_tests
    ref = hidden = None
    if os.path.exists(ENG05_TEST):
        try:
            with open(os.path.join(ENG05_HIDDEN_DIR, "reference_ledger.py")) as f:
                ref = f.read()
            with open(ENG05_TEST) as f:
                hidden = f.read()
        except OSError as e:
            fail(f"cannot read the ENG05 hidden suite: {e}")
            ref = hidden = None
    else:
        msg = ("eng05 grading checks skipped: hidden test source is not in this checkout "
               f"({len(manifest)} manifest entries; restore from "
               "origin/baseline/base-gsq-001 to run them)")
        # a skip is a status line, not a passing check: counting it made the totals differ between
        # default and --require-hidden runs of the same tree
        if require_hidden:
            fail(msg + " — rejected by --require-hidden")
        else:
            print("skip " + msg)

    # 1. eng05 grader must still discriminate the reference from the delivered defect, through the
    #    suite's own command (not a local shortcut).
    if ref is not None:
        try:
            with open(os.path.join(ENG05_HIDDEN_DIR, "delivered_ledger.py")) as f:
                deliv = f.read()
        except OSError as e:
            fail(f"cannot read the delivered ENG05 fixture: {e}")
            deliv = None
        if deliv is not None:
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
        # a candidate that prints the score it wants must not be graded as if it had earned it
        forged = '```python\nprint("28/28", flush=True)\nraise RuntimeError("forged")\n```'
        rc_forged, out_forged = grade("eng05-fix", forged)
        if rc_forged == 0:
            fail("a candidate that prints '28/28' and then raises is graded as a pass")
        else:
            ok("a candidate printing '28/28' cannot certify its own run (suite exit code required)")
        # the grader file being pinned does not pin the suite it runs: an inherited ENG05_HIDDEN used
        # to point the grader at a forged suite that printed the score it wanted
        fake_dir = tempfile.mkdtemp(prefix="val_fake_suite_")
        open(os.path.join(fake_dir, "fake.py"), "w").write('print("28/28 assertions passed")\n')
        old = os.environ.get("ENG05_HIDDEN")
        os.environ["ENG05_HIDDEN"] = os.path.join(fake_dir, "fake.py")
        try:
            rc_env, out_env = grade("eng05-fix", forged)
        finally:
            if old is None:
                os.environ.pop("ENG05_HIDDEN", None)
            else:
                os.environ["ENG05_HIDDEN"] = old
        if rc_env == 0:
            fail("an inherited ENG05_HIDDEN let a forged suite certify a failing candidate")
        else:
            ok("an inherited ENG05_HIDDEN cannot substitute the hidden suite")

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
    if hidden is not None:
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

    # 5. Resolution must be proved, not assumed: the script executed must be this checkout's, the
    #    passed env must be the env used, the checkout must be unchanged afterwards, and a checks
    #    directory from outside the tree must be refused. Graders still run unsandboxed - a
    #    pre-existing property of the harness, not something this check establishes - so the claim
    #    is about which script runs and where its output goes, not full confinement.
    reloc = tempfile.mkdtemp(prefix="val_env_")
    env = check_env({"CAMPAIGN_WORKDIR": reloc})
    # the longctx task grades without a hidden suite, so the relocation probe still exercises a real
    # grader run (eng05 would refuse at the pinned-suite check before writing anything)
    expected_wd = os.path.join(reloc, "longctx-retrieval")
    # identity: the script the command names must be this checkout's file, and the canonical graders
    # must match the committed blobs (a locally edited grader is not the experiment that was reviewed)
    expected_checks = os.path.realpath(os.path.join(ROOT, "tools", "campaign", "checks"))
    resolved_checks = os.path.realpath(env["CAMPAIGN_CHECKS"])
    if resolved_checks != expected_checks:
        fail(f"checks resolve to {resolved_checks}, not this checkout's {expected_checks}")
    else:
        ok("checks resolve to this checkout's own checks directory")
    before = _tree_snapshot()
    p, wd = run_check(dict(tasks["longctx-retrieval"]["check"]),
                      text="LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 06:12:44Z",
                      env=env)
    after = _tree_snapshot()
    if os.path.realpath(wd) != os.path.realpath(expected_wd):
        fail(f"check ignored the passed env: wrote to {wd}, expected {expected_wd}")
    elif not os.path.exists(os.path.join(expected_wd, "model_output.txt")):
        fail(f"check did not write its input under the relocated workdir {expected_wd}")
    elif after != before:
        added = sorted(set(after) - set(before))[:3]
        removed = sorted(set(before) - set(after))[:3]
        changed = sorted(k for k in set(after) & set(before) if after[k] != before[k])[:3]
        fail(f"the check changed the checkout: added {added} removed {removed} modified {changed}")
    else:
        ok("check writes its candidate under the passed workdir; no persistent file in the checkout "
           "changes (content-compared; transient files and writes outside the tree are not caught)")
    # a checks directory outside the tree must be refused, not silently used for grading
    foreign = tempfile.mkdtemp(prefix="val_foreign_")
    open(os.path.join(foreign, "longctx_grade.py"), "w").write(
        "import sys\nprint('RESULT: PASS')\n")
    for label, value in (("outside the campaign root", foreign),
                         ("inside the checkout", os.path.join(ROOT, "planted-checks")),
                         ("relative", "planted-checks")):
        try:
            check_env({"CAMPAIGN_CHECKS": value})
        except RefusedPath:
            ok(f"a CAMPAIGN_CHECKS {label} is refused")
        else:
            fail(f"a CAMPAIGN_CHECKS {label} was accepted: grading could use a different script "
                 f"and still report success")
    # the manifest travels with the tree (works without git); the validator additionally pins it to
    # the committed blobs, so editing a grader and the manifest together shows up here
    man = grader_manifest()
    suite_graders, shape_bad = set(), []
    for tid, t in tasks.items():
        argv, gp = checks_argv(t["check"], check_env())
        suite_graders.add(os.path.basename(gp))
        if argv[0] != sys.executable or argv[1] != "-I" or argv[2] != gp:
            shape_bad.append(tid)
    suite_graders = sorted(suite_graders)
    if shape_bad:
        fail(f"check commands do not have the shape [python, <canonical grader>, ...]: {shape_bad}")
    else:
        ok(f"all six commands run [this interpreter, canonical grader, ...args]: "
           f"{', '.join(suite_graders)}")
    # an interpreter option must not be able to stand in for the grader
    try:
        checks_argv({"cmd": 'python3 -c "print(1)" "${CAMPAIGN_CHECKS}/longctx_grade.py" .'},
                    check_env())
    except RefusedPath:
        ok("a grader passed as an argument to python3 -c is refused")
    else:
        fail("python3 -c with the grader as an argument was accepted: the grader need not run")
    missing = [g for g in suite_graders if g not in man]
    if missing:
        fail(f"graders used by the suite are not in SHA256SUMS: {missing}")
    else:
        ok(f"manifest covers every grader the suite names: {', '.join(suite_graders)}")
    drifted, unpinned = [], []
    for name in sorted(man):
        rel = os.path.join("tools", "campaign", "checks", name)
        want = _committed_digest(rel)
        if want is None:
            unpinned.append(name)
        elif want != man[name]:
            drifted.append(name)
    if drifted:
        fail(f"checks/SHA256SUMS disagrees with HEAD for: {drifted}")
    elif unpinned:
        fail(f"cannot pin SHA256SUMS to HEAD for: {unpinned} (not a git checkout or not committed)")
    else:
        ok(f"checks/SHA256SUMS matches the committed blobs in HEAD ({len(man)} graders)")
    argv, gp = checks_argv(dict(tasks["longctx-retrieval"]["check"]), check_env())
    if os.path.realpath(gp) == os.path.realpath(
            os.path.join(ROOT, "tools", "campaign", "checks", "longctx_grade.py")) \
            and argv[0] == sys.executable and argv[1] == "-I":
        ok("the longctx command runs this checkout's longctx_grade.py with this interpreter")
    else:
        fail(f"the longctx command resolves to {gp} via {argv[0]}, not this checkout's grader")
    # an unset variable must be an error, not a directory named after the variable
    bad_env = check_env({"CAMPAIGN_WORKDIR": ""})
    try:
        resolve_workdir(dict(tasks["eng05-fix"]["check"]), bad_env)
    except UnresolvedPath:
        ok("an unset CAMPAIGN_WORKDIR raises instead of creating a literal directory")
    else:
        fail("an unset CAMPAIGN_WORKDIR silently produced a workdir instead of raising")

    # completeness is a failure when it is required, and never a "passed check" either way
    if missing_tests and require_hidden:
        fail(f"{len(missing_tests)} hidden test source(s) absent: "
             + ", ".join(os.path.basename(x) for x in missing_tests[:5]))
    for n in notes:
        print("ok   " + n)
    for f in failures:
        print("FAIL " + f)
    if missing_tests and not require_hidden:
        print("PARTIAL: " + ", ".join(os.path.basename(x) for x in missing_tests[:5])
              + " absent; grading sign-off requires the restored copy (use --require-hidden)")
    print(f"\n{len(notes)} checks passed, {len(failures)} failed"
          + ("" if have_hidden else " (PARTIAL: hidden suites absent)"))
    return 1 if failures else 0


def env_tmp():
    import tempfile
    return tempfile.mkdtemp(prefix="val_env_")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RefusedPath as e:
        # a refusal is a result, not a crash: say what was refused and why, and fail
        print(f"REFUSED: {e}")
        sys.exit(2)
