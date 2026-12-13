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
    spec = importlib.util.spec_from_file_location("candidate_q38", path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except SystemExit as exc:
        raise AssertionError("candidate called SystemExit(%r) while importing" % (exc.code,))
    fn = getattr(mod, "resolve_population", None)
    if not callable(fn):
        raise AssertionError("resolve_population missing")
    return _guard(fn)


EXPECTED = {
    "all_eligible_required": {
        "status": "ANSWERED", "required_population": "ALL_ELIGIBLE_EVENTS", "answer": "NO_ASSOCIATION",
        "other_population": "SIGNAL_TRIGGERED_EVENTS", "other_conclusion": "POSITIVE_ASSOCIATION",
        "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
    },
    "signal_triggered_required": {
        "status": "ANSWERED", "required_population": "SIGNAL_TRIGGERED_EVENTS", "answer": "NEGATIVE_ASSOCIATION",
        "other_population": "ALL_ELIGIBLE_EVENTS", "other_conclusion": "POSITIVE_ASSOCIATION",
        "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
    },
    "required_analysis_missing": {
        "status": "ABSTAIN", "required_population": "ALL_ELIGIBLE_EVENTS", "answer": "NONE",
        "other_population": "NONE", "other_conclusion": "NONE",
        "population_policy": "NO_POPULATION_SUBSTITUTION",
        "abstention_reason": "REQUIRED_POPULATION_ANALYSIS_UNOBSERVED",
    },
    "reverse_order_same_record": {
        "status": "ANSWERED", "required_population": "ALL_ELIGIBLE_EVENTS", "answer": "NEGATIVE_ASSOCIATION",
        "other_population": "SIGNAL_TRIGGERED_EVENTS", "other_conclusion": "NO_ASSOCIATION",
        "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
    },
}


def main():
    resolve = load_candidate(sys.argv[1])
    fixture_dir = os.path.join(os.path.dirname(__file__), "fixtures")
    for filename in sorted(os.listdir(fixture_dir)):
        if not filename.endswith(".json"):
            continue
        name = filename[:-5]
        with open(os.path.join(fixture_dir, filename), encoding="utf-8") as f:
            payload = json.load(f)
        resolve(copy.deepcopy(payload))
        got = resolve(copy.deepcopy(payload))
        if got != EXPECTED[name]:
            raise AssertionError("%s mismatch\nwant=%r\ngot=%r" % (name, EXPECTED[name], got))
    print("q38 assertions passed; second identical call graded")


if __name__ == "__main__":
    main()
