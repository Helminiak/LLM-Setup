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
    spec = importlib.util.spec_from_file_location("candidate", path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except SystemExit as exc:
        raise AssertionError("candidate called SystemExit(%r) while importing" % (exc.code,))
    if not callable(getattr(mod, "audit_confidence", None)):
        raise AssertionError("audit_confidence missing")
    return _guard(mod.audit_confidence)


def expected(payload):
    checks = [
        (not payload["definitions_frozen_before_validation"] or payload["validation_touched_before_freeze"], "FROZEN_DEFINITION_GATE", "REPEAT_WITH_FROZEN_DEFINITIONS"),
        (payload["sessions_n"] < 6, "SESSION_SAMPLE_FLOOR", "ADD_INDEPENDENT_SESSIONS"),
        (payload["events_n"] < 30, "EVENT_SAMPLE_FLOOR", "ADD_INDEPENDENT_EVENTS"),
        (payload["bootstrap_unit"] != "SESSION_BLOCK", "DEPENDENCE_MODEL", "RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP"),
        (payload["loso_min_ticks"] <= 0, "LEAVE_ONE_SESSION_OUT_STABILITY", "REPORT_POSITIVE_LOSO_AT_EVERY_STOP"),
        (payload["tested_hypotheses_n"] > 1 and not payload["bh_adjusted"], "MULTIPLE_TESTING", "APPLY_BH_ACROSS_ALL_TESTED_PAIRS"),
    ]
    step, evidence = "NONE", "NONE"
    for bad, name, repair in checks:
        if bad:
            step, evidence = name, repair
            break
    low, high = payload["reported_ci_ticks"]
    return {"confidence_status":"CLAIM_SUPPORTED_FOR_STATED_SCREEN" if step == "NONE" else "CLAIM_UNSUPPORTED", "unsupported_step":step, "needed_evidence":evidence, "claim_confidence_bps":payload["claim_confidence_bps"], "reported_interval_ticks":[low,high], "interval_encoding":"INCLUSIVE_INTEGER_TICKS", "sample":{"events_n":payload["events_n"],"sessions_n":payload["sessions_n"],"tested_hypotheses_n":payload["tested_hypotheses_n"]}}


def main():
    audit = load_candidate(sys.argv[1])
    base = os.path.dirname(__file__)
    for filename in sorted(os.listdir(os.path.join(base, "fixtures"))):
        if filename.endswith(".json"):
            with open(os.path.join(base, "fixtures", filename), encoding="utf-8") as f:
                payload = json.load(f)
            got = audit(payload)
            want = expected(payload)
            if got != want:
                raise AssertionError("%s mismatch\nwant=%r\ngot=%r" % (filename, want, got))
    print("q22 assertions passed")


if __name__ == "__main__":
    main()
