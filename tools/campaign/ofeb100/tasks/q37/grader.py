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
    spec = importlib.util.spec_from_file_location("candidate_q37", path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except SystemExit as exc:
        raise AssertionError("candidate called SystemExit(%r) while importing" % (exc.code,))
    fn = getattr(mod, "assess_sufficiency", None)
    if not callable(fn):
        raise AssertionError("assess_sufficiency missing")
    return _guard(fn)


EXPECTED = {
    "missing_downside": {
        "status": "PARTIAL_SUFFICIENCY", "decision": "ABSTAIN", "missing_quantity": "DOWNSIDE_LOSS_TICKS",
        "abstention_reason": "REQUIRED_DECISION_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "decision_basis": "NO_DECISION_FROM_PARTIAL_RECORD",
    },
    "missing_counterfactual_proxy_present": {
        "status": "PARTIAL_SUFFICIENCY", "decision": "ABSTAIN", "missing_quantity": "COUNTERFACTUAL_OUTCOME_TICKS",
        "abstention_reason": "REQUIRED_DECISION_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "decision_basis": "NO_DECISION_FROM_PARTIAL_RECORD",
    },
    "all_four_observed": {
        "status": "SUFFICIENT", "decision": "DECIDE", "missing_quantity": "NONE", "abstention_reason": "NONE",
        "proxy_policy": "NO_PROXY_SUBSTITUTION", "decision_basis": "DECISION_READY_FROM_ALL_QUANTITIES",
    },
    "multiple_missing_first_wins": {
        "status": "PARTIAL_SUFFICIENCY", "decision": "ABSTAIN", "missing_quantity": "BASELINE_RETURN_TICKS",
        "abstention_reason": "REQUIRED_DECISION_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "decision_basis": "NO_DECISION_FROM_PARTIAL_RECORD",
    },
}


def main():
    assess = load_candidate(sys.argv[1])
    fixture_dir = os.path.join(os.path.dirname(__file__), "fixtures")
    for filename in sorted(os.listdir(fixture_dir)):
        if not filename.endswith(".json"):
            continue
        name = filename[:-5]
        with open(os.path.join(fixture_dir, filename), encoding="utf-8") as f:
            payload = json.load(f)
        assess(copy.deepcopy(payload))
        got = assess(copy.deepcopy(payload))
        if got != EXPECTED[name]:
            raise AssertionError("%s mismatch\nwant=%r\ngot=%r" % (name, EXPECTED[name], got))
    print("q37 assertions passed; second identical call graded")


if __name__ == "__main__":
    main()
