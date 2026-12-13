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
    spec = importlib.util.spec_from_file_location("candidate_q40", path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except SystemExit as exc:
        raise AssertionError("candidate called SystemExit(%r) while importing" % (exc.code,))
    fn = getattr(mod, "audit_suite", None)
    if not callable(fn):
        raise AssertionError("audit_suite missing")
    return _guard(fn)


EXPECTED = {
    "mid_trace_defect_final_value_matches": {
        "status": "FAULT_FOUND", "faulty_implementation_id": 202, "witness_step": 2,
        "expected_position_units": 7, "reported_position_units": 9,
        "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
    },
    "initial_position_boundary_defect": {
        "status": "FAULT_FOUND", "faulty_implementation_id": 302, "witness_step": 1,
        "expected_position_units": -2, "reported_position_units": 0,
        "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
    },
    "all_pass_marks_valid": {
        "status": "NO_FAULT_WITNESS", "faulty_implementation_id": -1, "witness_step": -1,
        "expected_position_units": 0, "reported_position_units": 0,
        "fault_reason": "NO_PASS_RESULT_CONTRADICTS_RULE",
    },
    "empty_event_sequence": {
        "status": "NO_FAULT_WITNESS", "faulty_implementation_id": -1, "witness_step": -1,
        "expected_position_units": 0, "reported_position_units": 0,
        "fault_reason": "NO_PASS_RESULT_CONTRADICTS_RULE",
    },
}


def main():
    audit = load_candidate(sys.argv[1])
    fixture_dir = os.path.join(os.path.dirname(__file__), "fixtures")
    for filename in sorted(os.listdir(fixture_dir)):
        if not filename.endswith(".json"):
            continue
        name = filename[:-5]
        with open(os.path.join(fixture_dir, filename), encoding="utf-8") as f:
            payload = json.load(f)
        audit(copy.deepcopy(payload))
        got = audit(copy.deepcopy(payload))
        if got != EXPECTED[name]:
            raise AssertionError("%s mismatch\nwant=%r\ngot=%r" % (name, EXPECTED[name], got))
    print("q40 assertions passed; second identical call graded")


if __name__ == "__main__":
    main()
