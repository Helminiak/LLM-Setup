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
    spec = importlib.util.spec_from_file_location("candidate_q32", path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except SystemExit as exc:
        raise AssertionError("candidate called SystemExit(%r) while importing" % (exc.code,))
    fn = getattr(mod, "audit_construction", None)
    if not callable(fn):
        raise AssertionError("audit_construction missing")
    return _guard(fn)


EXPECTED = {
    "outcome_conditioned": {
        "edge_status": "ARTEFACT_RISK", "mechanism": "OUTCOME_CONDITIONING",
        "distinguishing_test": "REBUILD_LABELS_WITHOUT_FUTURE_OUTCOME_SELECTION",
    },
    "survivor_universe": {
        "edge_status": "ARTEFACT_RISK", "mechanism": "SURVIVORSHIP_BIAS",
        "distinguishing_test": "REBUILD_UNIVERSE_AS_OF_SIGNAL_TIME",
    },
    "clean_as_of_all_signals": {
        "edge_status": "NO_CONSTRUCTION_ARTEFACT", "mechanism": "NONE", "distinguishing_test": "NONE",
    },
    "both_defects_outcome_precedes": {
        "edge_status": "ARTEFACT_RISK", "mechanism": "OUTCOME_CONDITIONING",
        "distinguishing_test": "REBUILD_LABELS_WITHOUT_FUTURE_OUTCOME_SELECTION",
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
    print("q32 assertions passed; second identical call graded")


if __name__ == "__main__":
    main()
