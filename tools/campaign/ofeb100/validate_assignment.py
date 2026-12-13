#!/usr/bin/env python3
"""Validate one OFEB-100 assignment mechanically.

Usage: python3 tools/campaign/ofeb100/validate_assignment.py q01 [--json]

Checks, in order:
  SCHEMA OK          task.json matches the runner contract and the brief
  FILES OK           spec, fixtures, reference, grader, >=3 mutants, cases.json present
  GRADER CLEAN       grader does not import the reference, does not read the network or environment
  REFERENCE PASS     the reference implementation, wrapped as a candidate answer, is accepted
  MUTANT mN CAUGHT   every mutant is rejected
  ALT PASS           an independently written correct alternative is accepted, if one is supplied
  DETERMINISTIC      two consecutive grading runs agree
  CASES OK           cases.json covers positive, negative, ambiguous/boundary as the brief requires
  VALIDATED          all of the above

Writes RECEIPT.md in the assignment directory. Exits 0 only if the assignment validates.
Nothing here needs a model, a GPU or the network.
"""
import argparse
import hashlib
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
TASKS = os.path.join(ROOT, "tasks")
RISK = {"q13", "q14", "q15", "q16", "q19", "q20", "q33", "q34", "q37", "q38", "q39", "q40"}
STAGE2_MIN = 21
MIN_MUTANTS = 3
INVARIANT_VOCAB = {
    "no_entry_invalid_state", "no_unauthorized_size_increase", "no_risk_budget_violation",
    "no_duplicate_execution", "no_unintended_reversal", "partial_fill_correctness",
    "position_reconciliation", "deterministic_limits", "failsafe_on_stale_or_unknown",
    "emergency_inhibition",
}


class Result:
    def __init__(self):
        self.lines = []
        self.ok = True

    def add(self, name, passed, detail=""):
        self.lines.append((name, bool(passed), detail))
        if not passed:
            self.ok = False
        return passed


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def fence(path):
    body = open(path).read()
    return "```python\n" + body.rstrip("\n") + "\n```\n"


def run_grader(adir, artifact_text, timeout=300):
    wd = tempfile.mkdtemp(prefix="ofeb-")
    try:
        with open(os.path.join(wd, "model_output.txt"), "w") as f:
            f.write(artifact_text)
        cmd = "python3 %s ." % os.path.join(adir, "grader.py")
        p = subprocess.run(cmd, shell=True, cwd=wd, capture_output=True, text=True, timeout=timeout)
        tail = (p.stdout + p.stderr).strip().splitlines()[-6:]
        return p.returncode, tail
    finally:
        shutil.rmtree(wd, ignore_errors=True)


def check_schema(adir, task, res, tid):
    problems = []
    if task.get("id") != "ofeb-%s" % tid:
        problems.append("id is %r, expected ofeb-%s" % (task.get("id"), tid))
    if not task.get("category"):
        problems.append("category missing")
    prompt = task.get("prompt") or ""
    if len(prompt) < 400:
        problems.append("prompt too short to be a complete instruction (%d chars)" % len(prompt))
    if "```python" not in prompt and "```json" not in prompt:
        problems.append("prompt does not state the fenced artifact contract")
    if task.get("max_tokens") not in (4096, 8192, 12288):
        problems.append("max_tokens %r not in {4096, 8192, 12288}" % task.get("max_tokens"))
    chk = task.get("check") or {}
    if not chk.get("cmd", "").endswith("grader.py ."):
        problems.append("check.cmd must run this assignment's grader.py with workdir '.'")
    if ("tasks/%s/" % tid) not in chk.get("cmd", ""):
        problems.append("check.cmd does not point at tasks/%s/grader.py" % tid)
    if (chk.get("write") or {}).get("path") != "model_output.txt":
        problems.append("check.write.path must be model_output.txt")
    if not isinstance(chk.get("timeout"), int) or chk["timeout"] > 600:
        problems.append("check.timeout missing or above 600 s")
    rc = bool(task.get("risk_critical"))
    if tid in RISK and not rc:
        problems.append("%s is risk-critical and must set risk_critical=true" % tid)
    if rc:
        inv = task.get("invariants") or []
        if not inv:
            problems.append("risk-critical task lists no invariants")
        unknown = [i for i in inv if i not in INVARIANT_VOCAB]
        if unknown:
            problems.append("unknown invariants %s" % unknown)
    return res.add("SCHEMA OK", not problems, "; ".join(problems))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    tid = args.task.lower()
    adir = os.path.join(TASKS, tid)
    res = Result()

    if not os.path.isdir(adir):
        print("SCHEMA FAIL: %s does not exist" % adir)
        return 1

    tpath = os.path.join(adir, "task.json")
    if not os.path.isfile(tpath):
        print("SCHEMA FAIL: task.json missing")
        return 1
    try:
        task = json.load(open(tpath))
    except Exception as e:
        print("SCHEMA FAIL: task.json is not valid JSON: %s" % e)
        return 1

    check_schema(adir, task, res, tid)

    missing = [f for f in ("spec.md", "reference.py", "grader.py", "cases.json") if not os.path.isfile(os.path.join(adir, f))]
    fixtures = []
    fdir = os.path.join(adir, "fixtures")
    if os.path.isdir(fdir):
        fixtures = [f for f in os.listdir(fdir) if f.endswith(".json")]
    if not fixtures:
        missing.append("fixtures/*.json")
    mdir = os.path.join(adir, "mutants")
    mutants = sorted(f for f in os.listdir(mdir) if re.match(r"^m\d+.*\.py$", f)) if os.path.isdir(mdir) else []
    if len(mutants) < MIN_MUTANTS:
        missing.append("at least %d mutants (found %d)" % (MIN_MUTANTS, len(mutants)))
    if int(tid[1:]) >= STAGE2_MIN and not os.path.isfile(os.path.join(adir, "alt_correct.py")):
        missing.append("alt_correct.py (stage 2 requires an alternative valid implementation)")
    if int(tid[1:]) >= STAGE2_MIN:
        spec = open(os.path.join(adir, "spec.md")).read() if os.path.isfile(os.path.join(adir, "spec.md")) else ""
        if "boundaries" not in spec.lower():
            missing.append("spec.md needs a Boundaries section (stage 2)")
    res.add("FILES OK", not missing, "missing: %s" % missing if missing else "%d fixtures, %d mutants" % (len(fixtures), len(mutants)))

    grader_src = open(os.path.join(adir, "grader.py")).read() if os.path.isfile(os.path.join(adir, "grader.py")) else ""
    dirty = []
    if re.search(r"^\s*(from|import)\s+reference", grader_src, re.M):
        dirty.append("grader imports reference")
    # Parse rather than substring-scan: a grader that merely NAMES a forbidden module in a denylist is not
    # touching the network, and a comment mentioning one is not either. Only real imports and real attribute
    # access count.
    try:
        _gtree = ast.parse(grader_src) if grader_src else None
    except SyntaxError:
        _gtree = None
        dirty.append("grader is not valid python")
    if _gtree is not None:
        _net = {"urllib", "requests", "socket", "http", "ftplib", "telnetlib", "smtplib"}
        for _n in ast.walk(_gtree):
            if isinstance(_n, ast.Import):
                for _a in _n.names:
                    if _a.name.split(".")[0] in _net:
                        dirty.append("grader imports %s" % _a.name)
            elif isinstance(_n, ast.ImportFrom):
                if (_n.module or "").split(".")[0] in _net:
                    dirty.append("grader imports %s" % _n.module)
            elif isinstance(_n, ast.Attribute) and isinstance(_n.value, ast.Name):
                if _n.value.id == "os" and _n.attr in {"environ", "getenv"}:
                    dirty.append("grader reads the environment via os.%s" % _n.attr)
    res.add("GRADER CLEAN", not dirty, "; ".join(dirty))

    if missing or dirty:
        return report(res, adir, tid, task, args)

    ref = os.path.join(adir, "reference.py")
    rc, tail = run_grader(adir, fence(ref))
    res.add("REFERENCE PASS", rc == 0, "rc=%d %s" % (rc, tail))

    inv_mutants = {}
    for m in mutants:
        src = open(os.path.join(mdir, m)).read()
        mm = re.search(r"#\s*violates:\s*([a-z_,\s]+)", src)
        if mm:
            for name in re.split(r"[,\s]+", mm.group(1).strip()):
                if name:
                    inv_mutants.setdefault(name, []).append(m)
    declared = set(task.get("invariants") or [])
    if declared:
        uncovered = sorted(declared - set(inv_mutants))
        res.add("INVARIANT MUTANTS", not uncovered,
                "declared invariants with no mutant declaring '# violates:': %s" % uncovered if uncovered
                else "%d/%d invariants have a dedicated mutant" % (len(declared), len(declared)))
    for m in mutants:
        mrc, mtail = run_grader(adir, fence(os.path.join(mdir, m)))
        res.add("MUTANT %s CAUGHT" % m.replace(".py", ""), mrc != 0, "rc=%d %s" % (mrc, mtail[-1:] if mtail else ""))

    alt = os.path.join(adir, "alt_correct.py")
    if os.path.isfile(alt):
        pass
    if os.path.isfile(alt):
        arc, atail = run_grader(adir, fence(alt))
        res.add("ALT PASS", arc == 0, "rc=%d %s" % (arc, atail))

    rc1, _ = run_grader(adir, fence(ref))
    rc2, _ = run_grader(adir, fence(ref))
    res.add("DETERMINISTIC", rc1 == rc2 == 0, "reference rc %d then %d" % (rc1, rc2))

    cases = {}
    try:
        cases = json.load(open(os.path.join(adir, "cases.json")))
    except Exception as e:
        res.add("CASES OK", False, "cases.json unreadable: %s" % e)
    else:
        cl = cases.get("cases") if isinstance(cases, dict) else cases
        if not isinstance(cl, list) or len(cl) < 4:
            res.add("CASES OK", False, "cases.json must list at least 4 cases")
        else:
            kinds = {str(c.get("kind", "")).lower() for c in cl if isinstance(c, dict)}
            need = {"positive", "negative"}
            problems = []
            if int(tid[1:]) >= STAGE2_MIN:
                npos = sum(1 for c in cl if isinstance(c, dict) and c.get("kind") == "positive")
                if npos < 2:
                    problems.append("stage 2 requires at least two positive cases, found %d" % npos)
            if not need <= kinds:
                problems.append("missing kinds %s (have %s)" % (sorted(need - kinds), sorted(kinds)))
            if tid in {"q03", "q04", "q05", "q06", "q07", "q08", "q10"} and "ambiguous" not in kinds:
                problems.append("inference domain needs an ambiguous case")
            if (task.get("causality_probe") or tid in {"q02", "q11", "q17", "q18"}) and "causality" not in kinds:
                problems.append("needs a causality case")
            if task.get("risk_critical"):
                if "risk" not in kinds:
                    problems.append("risk-critical task needs a risk case")
                declared = set(task.get("invariants") or [])
                covered = set()
                for c in cl:
                    if isinstance(c, dict) and c.get("kind") == "risk":
                        covered |= set(c.get("invariants") or [])
                missing_inv = sorted(declared - covered)
                if missing_inv:
                    problems.append("declared invariants with no case naming them: %s" % missing_inv)
                untagged = [c.get("name") for c in cl if isinstance(c, dict) and c.get("kind") == "risk"
                            and not c.get("invariants")]
                if untagged:
                    problems.append("risk cases without an invariants list: %s" % untagged[:4])
            res.add("CASES OK", not problems, "; ".join(problems) or "%d cases, kinds %s" % (len(cl), sorted(kinds)))

    return report(res, adir, tid, task, args)


def report(res, adir, tid, task, args):
    # A3: every declared invariant needs multiple cases including a boundary case
    declared_all = set(task.get("invariants") or [])
    if declared_all:
        try:
            _cj = json.load(open(os.path.join(adir, "cases.json")))
            _cl = _cj["cases"] if isinstance(_cj, dict) else _cj
        except Exception:
            _cl = []
        cls_cov = {}
        for c in _cl:
            if not isinstance(c, dict):
                continue
            for name in (c.get("invariants") or []):
                d = cls_cov.setdefault(name, {"cases": 0, "boundary": 0})
                d["cases"] += 1
                blob = (str(c.get("name", "")) + " " + str(c.get("kind", ""))).lower()
                if "boundary" in blob or "exact" in blob or c.get("boundary"):
                    d["boundary"] += 1
        thin = [n for n in sorted(declared_all)
                if cls_cov.get(n, {}).get("cases", 0) < 2 or cls_cov.get(n, {}).get("boundary", 0) < 1]
        res.add("CLASS COVERAGE", not thin,
                ("invariants needing >=2 cases including a boundary case: %s" % thin) if thin
                else "every invariant has multiple cases including a boundary case")

    # the check command must work from a foreign working directory, the way the runner invokes it
    _chk = task.get("check") or {}
    if _chk.get("cmd"):
        import tempfile as _tf, shutil as _sh
        _wd = _tf.mkdtemp()
        try:
            _ref = open(os.path.join(adir, "reference.py")).read()
            open(os.path.join(_wd, "model_output.txt"), "w").write("```python\n" + _ref.rstrip() + "\n```\n")
            _cmd = _chk["cmd"]
            _root = os.path.abspath(__file__)
            while not os.path.isdir(os.path.join(_root, ".git")) and _root != "/":
                _root = os.path.dirname(_root)
            _parts = _cmd.split()
            for _i, _p in enumerate(_parts):
                if (_p.startswith("tools/") or _p.startswith("./tools/")) and not os.path.isabs(_p):
                    _parts[_i] = os.path.join(_root, _p.lstrip("./"))
            _r = subprocess.run(" ".join(_parts), shell=True, cwd=_wd, capture_output=True, text=True, timeout=300)
            res.add("CHECK PORTABLE", _r.returncode == 0,
                    "check command returns %d from a foreign cwd%s" % (
                        _r.returncode, "" if _r.returncode == 0 else
                        " — a relative tool path resolves against the work directory and every answer is rejected: "
                        + (''.join(_r.stderr.splitlines()[:1])[:120])))
        except Exception as _e:
            res.add("CHECK PORTABLE", False, "could not run the check from a foreign cwd: %s" % _e)
        finally:
            _sh.rmtree(_wd, ignore_errors=True)

    res.add("VALIDATED", res.ok)
    if args.json:
        print(json.dumps({"task": tid, "ok": res.ok,
                          "checks": [{"name": n, "pass": p, "detail": d} for n, p, d in res.lines]}, indent=1))
    else:
        for n, p, d in res.lines:
            print("%-24s %s%s" % (n, "PASS" if p else "FAIL", ("  " + d) if (d and not p) else ""))
    if res.ok and not args.json:
        write_receipt(adir, tid, task)
    return 0 if res.ok else 1


def write_receipt(adir, tid, task):
    files = {}
    for base, _, names in os.walk(adir):
        for n in sorted(names):
            if n == "RECEIPT.md":
                continue
            p = os.path.join(base, n)
            files[os.path.relpath(p, adir)] = sha(p)
    body = [
        "# RECEIPT — %s" % tid,
        "",
        "Validator: tools/campaign/ofeb100/validate_assignment.py",
        "State: VALIDATED (reference accepted, every mutant caught, deterministic)",
        "Risk-critical: %s" % bool(task.get("risk_critical")),
        "Invariants: %s" % (task.get("invariants") or "none"),
        "Budgets: max_tokens %s, grader timeout %s s" % (task.get("max_tokens"), (task.get("check") or {}).get("timeout")),
        "",
        "## File hashes (sha256)",
        "",
    ]
    body += ["- `%s` %s" % (k, v) for k, v in sorted(files.items())]
    with open(os.path.join(adir, "RECEIPT.md"), "w") as f:
        f.write("\n".join(body) + "\n")


if __name__ == "__main__":
    sys.exit(main())
