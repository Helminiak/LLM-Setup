import copy
import importlib.util
import json
import os
import sys


def load_candidate(workdir):
    text = open(os.path.join(workdir, "model_output.txt"), encoding="utf-8").read()
    if text.count("```python") != 1 or text.count("```") != 2:
        raise AssertionError("exactly one python fence required")
    body = text.split("```python", 1)[1].split("```", 1)[0]
    path = os.path.join(workdir, "candidate.py")
    open(path, "w", encoding="utf-8").write(body)
    spec = importlib.util.spec_from_file_location("candidate_q39", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fn = getattr(mod, "audit_implementation", None)
    if not callable(fn):
        raise AssertionError("audit_implementation missing")
    return fn


EXPECTED = {
    "inclusive_boundary_divergence": {
        "status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
        "witness_input_ticks": 8, "expected_action": "ENTER_LONG", "observed_action": "HOLD",
        "evidence": "OBSERVED_RUN_WITNESS",
    },
    "interior_divergence": {
        "status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
        "witness_input_ticks": 9, "expected_action": "ENTER_LONG", "observed_action": "EXIT_LONG",
        "evidence": "OBSERVED_RUN_WITNESS",
    },
    "first_witness_wins": {
        "status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
        "witness_input_ticks": -3, "expected_action": "EXIT_LONG", "observed_action": "HOLD",
        "evidence": "OBSERVED_RUN_WITNESS",
    },
    "no_witness_no_fault": {
        "status": "NO_DIVERGENCE", "divergence_kind": "NO_DIVERGENCE",
        "witness_input_ticks": -1, "expected_action": "NONE", "observed_action": "NONE",
        "evidence": "NO_WITNESS_NO_FAULT",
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
    print("q39 assertions passed; second identical call graded")


if __name__ == "__main__":
    main()
