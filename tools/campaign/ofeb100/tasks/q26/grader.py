import copy
import importlib.util
import json
import os
import sys


def _guard(fn):
    """A candidate that calls SystemExit(0) used to end the grader process with exit status 0,
    which any harness reading only the exit code reports as a pass. Catch it here and turn it into
    an assertion failure, and do the same for a module that exits while being imported."""
    def wrapped(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except SystemExit as exc:
            raise AssertionError("candidate called SystemExit(%r)" % (exc.code,))
        except KeyboardInterrupt:
            raise AssertionError("candidate called KeyboardInterrupt")
    return wrapped


def load_candidate(workdir):
    text = open(os.path.join(workdir, "model_output.txt"), encoding="utf-8").read()
    if text.count("```python") != 1 or text.count("```") != 2:
        raise AssertionError("exactly one python fence required")
    body = text.split("```python", 1)[1].split("```", 1)[0]
    path = os.path.join(workdir, "candidate.py")
    open(path, "w", encoding="utf-8").write(body)
    spec = importlib.util.spec_from_file_location("candidate_q26", path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except SystemExit as exc:
        raise AssertionError("candidate called SystemExit(%r) while importing" % (exc.code,))
    fn = getattr(mod, "audit_holdout", None)
    if not callable(fn):
        raise AssertionError("audit_holdout missing")
    return _guard(fn)


def expected(p):
    checks = [
        (p["selection_timing"] == "AFTER_HOLDOUT", "HELDOUT_RESULT_SELECTION", "FREEZE_SELECTION_BEFORE_HOLDOUT_AND_RETEST_ON_UNTOUCHED_HOLDOUT"),
        (p["universe_definition"] == "SURVIVORS_AT_END", "SURVIVOR_BIASED_UNIVERSE", "INCLUDE_ALL_ENTRY_ELIGIBLE_ENTITIES_AND_TRACK_NON_SURVIVORS"),
        (not p["definitions_frozen_before_holdout"], "DEFINITIONS_NOT_FROZEN", "FREEZE_DEFINITIONS_BEFORE_HOLDOUT_ACCESS"),
        (p["bootstrap_unit"] != "SESSION_BLOCK", "EVENT_IID_BOOTSTRAP", "RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP"),
        (p["loso_min_ticks"] <= 0, "LOSO_NOT_POSITIVE", "REPORT_POSITIVE_LOSO_AT_EVERY_STOP"),
        (p["tested_variants_n"] > 1 and not p["bh_adjusted"], "MULTIPLE_TESTING_NOT_CORRECTED", "APPLY_BH_ACROSS_ALL_TESTED_VARIANTS"),
    ]
    step, evidence = "NONE", "NONE"
    for bad, name, repair in checks:
        if bad:
            step, evidence = name, repair
            break
    return {"claim_status": "CLAIM_UNSUPPORTED" if step != "NONE" else "CLAIM_SUPPORTED_FOR_STATED_UNIVERSE",
            "selection_step": step, "required_evidence": evidence,
            "estimate_ticks": p["estimate_ticks"], "interval_ticks": list(p["ci95_ticks"]),
            "interval_encoding": "INCLUSIVE_INTEGER_TICKS"}


def main():
    audit = load_candidate(sys.argv[1])
    fixture_dir = os.path.join(os.path.dirname(__file__), "fixtures")
    for filename in sorted(os.listdir(fixture_dir)):
        if not filename.endswith(".json"):
            continue
        with open(os.path.join(fixture_dir, filename), encoding="utf-8") as f:
            payload = json.load(f)
        audit(copy.deepcopy(payload))
        got = audit(copy.deepcopy(payload))
        want = expected(payload)
        if got != want:
            raise AssertionError("%s mismatch\nwant=%r\ngot=%r" % (filename, want, got))
    print("q26 assertions passed; second identical call graded")


if __name__ == "__main__":
    main()
