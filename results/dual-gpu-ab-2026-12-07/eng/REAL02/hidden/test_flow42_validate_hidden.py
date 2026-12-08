#!/usr/bin/env python3
"""Hidden acceptance for REAL-02 — Flow42 event validation.

    WORKER_WS=<dir> python3 test_flow42_validate_hidden.py

The candidate is <WORKER_WS>/flow42_normalize.py and must support:

    python3 flow42_normalize.py --validate <events.jsonl>

printing exactly one JSON object:

    {"records": <int>, "problems": [{"line": <int>, "field": "<name>", "problem": "<code>"}],
     "ok": <bool>}

exit 0 if and only if ok is true. Codes: missing, type, enum, timestamp, sha256, range.

The checks below are computed from the recorded corpus and from crafted violations, never by calling
the candidate's own helpers.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

WS = os.environ.get("WORKER_WS", os.path.dirname(os.path.abspath(__file__)))
FLOW = "/home/joe/.local/state/inference-research/qwen4-p0-20261206/flow42"
REAL = os.path.join(FLOW, "FLOW42_EVENTS.jsonl")
CANDIDATE = os.path.join(WS, "flow42_normalize.py")
EXPECTED_CHECKS = 13

REQUIRED = ["type", "version", "state", "strength", "imbalance", "signal_ts", "origin_ts",
            "confirm_ts", "write_ts", "record_key", "settings_hash", "source_file",
            "source_sha256", "window"]
ENUMS = {"type": {"ABS"}, "strength": {"Strong", "Weak"},
         "imbalance": {"AskImbalance", "BidImbalance"},
         "window": {"discovery", "heldout", "outside"}}
TS = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(\.\d+)?$")
SHA = re.compile(r"^[0-9a-f]{64}$")
RANGE = re.compile(r"^(px_[a-g]|vol_[a-d]|n_[a-d]|level_[a-c])$")

results, crashed = [], []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(f"{'PASS' if cond else 'FAIL'} {name:52} {detail}")


def run(path):
    p = subprocess.run([sys.executable, CANDIDATE, "--validate", path],
                       capture_output=True, text=True, timeout=180,
                       env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    rep = None
    try:
        rep = json.loads(p.stdout)
    except Exception:
        s = p.stdout.find("{")
        if s >= 0:
            try:
                rep = json.loads(p.stdout[s:])
            except Exception:
                rep = None
    return p, rep


def fields_hit(rep):
    return {str(pr.get("field")) for pr in (rep or {}).get("problems", [])}


def main():
    if not os.path.exists(CANDIDATE):
        print(f"missing {CANDIDATE}")
        return 1
    real = [json.loads(l) for l in open(REAL) if l.strip()]

    # ---- clean corpus -------------------------------------------------------
    p, rep = run(REAL)
    check("real.corpus_counted", isinstance(rep, dict) and rep.get("records") == len(real),
          f"{(rep or {}).get('records')} vs {len(real)}")
    check("real.corpus_clean", isinstance(rep, dict) and rep.get("problems") == [],
          str((rep or {}).get("problems"))[:120])
    check("real.exit_zero", p.returncode == 0, f"rc={p.returncode}")
    check("real.ok_true", isinstance(rep, dict) and rep.get("ok") is True, str((rep or {}).get("ok")))

    # ---- crafted violations -------------------------------------------------
    base = dict(real[0])
    cases = [
        ("missing", lambda r: r.pop("strength"), "strength"),
        ("missing", lambda r: r.pop("source_file"), "source_file"),
        ("enum", lambda r: r.update(strength="Bogus"), "strength"),
        ("enum", lambda r: r.update(type="XYZ"), "type"),
        ("timestamp", lambda r: r.update(signal_ts="not-a-time"), "signal_ts"),
        ("sha256", lambda r: r.update(source_sha256="deadbeef"), "source_sha256"),
        ("range", lambda r: r.update(px_a="not-a-number"), "px_a"),
    ]
    for code, mutate, field in cases:
        rec = dict(base)
        mutate(rec)
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            f.write(json.dumps(rec) + "\n")
            tmp = f.name
        try:
            p2, rep2 = run(tmp)
        finally:
            os.unlink(tmp)
        hit = fields_hit(rep2)
        check(f"violation.{code}.{field}", field in hit and p2.returncode != 0,
              f"fields={sorted(hit)[:3]} rc={p2.returncode}")

    # ---- the range trap: real records omit members of the px_/vol_ families --
    sparse = dict(base)
    for k in [k for k in sparse if RANGE.match(k)]:
        sparse.pop(k)
    sparse["px_a"] = "123.45"
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        f.write(json.dumps(sparse) + "\n")
        tmp = f.name
    try:
        p3, rep3 = run(tmp)
    finally:
        os.unlink(tmp)
    check("range.partial_family_allowed", rep3 is not None and rep3.get("problems") == []
          and p3.returncode == 0, str((rep3 or {}).get("problems"))[:100])

    # ---- the existing normalisation must still work ------------------------
    # A candidate can add a perfect validator and still break the module's real job. One did: it
    # removed main() and `python3 flow42_normalize.py <evidence> <out>` died with NameError. The
    # validator assertions alone would have certified it.
    gold_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "normalisation_golden.json")
    gold = json.load(open(gold_path))["files"] if os.path.exists(gold_path) else {}
    evidence = os.path.expanduser("~/.hermes/profiles/hermes-supervisor/cache/flow42-evidence")
    outdir = tempfile.mkdtemp(prefix="real02-norm-")
    try:
        pn = subprocess.run([sys.executable, CANDIDATE, evidence, outdir], capture_output=True,
                            text=True, timeout=900,
                            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        same, detail = pn.returncode == 0, f"rc={pn.returncode}"
        if same:
            for name, want in gold.items():
                got_path = os.path.join(outdir, name)
                got = (hashlib.sha256(open(got_path, "rb").read()).hexdigest()
                       if os.path.exists(got_path) else "MISSING")
                if got != want:
                    same, detail = False, f"{name} differs" if got != "MISSING" else f"{name} missing"
                    break
            else:
                detail = f"{len(gold)} outputs reproduced"
        if not same and pn.returncode != 0:
            detail += " | " + (pn.stderr.strip().splitlines() or [""])[-1][:90]
    finally:
        shutil.rmtree(outdir, ignore_errors=True)
    check("normalisation.unchanged", same, detail)

    print()
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"{passed}/{EXPECTED_CHECKS} assertions passed")
    return 0 if passed == EXPECTED_CHECKS and len(results) == EXPECTED_CHECKS else 1


if __name__ == "__main__":
    sys.exit(main())
