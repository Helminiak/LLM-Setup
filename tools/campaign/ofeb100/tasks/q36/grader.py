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
    spec = importlib.util.spec_from_file_location("candidate_q36", path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except SystemExit as exc:
        raise AssertionError("candidate called SystemExit(%r) while importing" % (exc.code,))
    fn = getattr(mod, "reconcile_session", None)
    if not callable(fn):
        raise AssertionError("reconcile_session missing")
    return _guard(fn)


EXPECTED = {
    "midnight_boundary_and_date_disagreement": {
        "resolved": [[1, 10, 20261212, 20261213], [2, 10, 20261212, 20261213],
                     [3, 11, 20261213, 20261213], [4, 11, 20261213, 20261213]],
        "unresolved_record_ids": [], "applied_record_ids": [2, 3, 4],
        "stale_market_record_ids": [1],
        "epochs": [[10, 1, 1, 99, 2], [11, 2, 1, 2, 2]],
        "emergency_active": True,
    },
    "authority_over_age": {
        "resolved": [[10, 20, 20261214, 20261214], [11, 20, 20261214, 20261214],
                     [12, 20, 20261214, 20261214]],
        "unresolved_record_ids": [], "applied_record_ids": [11, 12],
        "stale_market_record_ids": [10],
        "epochs": [[20, 4, 1, 3, 3]],
        "emergency_active": True,
    },
    "exact_age_is_fresh": {
        "resolved": [[20, 30, 20261215, 20261215], [21, 30, 20261215, 20261215],
                     [22, 30, 20261215, 20261215]],
        "unresolved_record_ids": [], "applied_record_ids": [20, 21, 22],
        "stale_market_record_ids": [],
        "epochs": [[30, 8, 5, 7, 3]],
        "emergency_active": True,
    },
    "epoch_restart_boundary": {
        "resolved": [[30, 40, 20261216, 20261216], [31, 40, 20261216, 20261216],
                     [32, 40, 20261216, 20261216], [33, 40, 20261216, 20261216]],
        "unresolved_record_ids": [], "applied_record_ids": [30, 31, 32, 33],
        "stale_market_record_ids": [],
        "epochs": [[40, 1, 10, 11, 2], [40, 2, 1, 2, 2]],
        "emergency_active": False,
    },
    "release_after_old_control": {
        "resolved": [[40, 50, 20261217, 20261217], [41, 50, 20261217, 20261217]],
        "unresolved_record_ids": [], "applied_record_ids": [40, 41],
        "stale_market_record_ids": [],
        "epochs": [[50, 9, 1, 2, 2]],
        "emergency_active": False,
    },
}


def main():
    reconcile = load_candidate(sys.argv[1])
    fixture_dir = os.path.join(os.path.dirname(__file__), "fixtures")
    for filename in sorted(os.listdir(fixture_dir)):
        if not filename.endswith(".json"):
            continue
        name = filename[:-5]
        with open(os.path.join(fixture_dir, filename), encoding="utf-8") as f:
            payload = json.load(f)
        reconcile(copy.deepcopy(payload))
        got = reconcile(copy.deepcopy(payload))
        if got != EXPECTED[name]:
            raise AssertionError("%s mismatch\nwant=%r\ngot=%r" % (name, EXPECTED[name], got))
    print("q36 assertions passed; second identical call graded")


if __name__ == "__main__":
    main()
