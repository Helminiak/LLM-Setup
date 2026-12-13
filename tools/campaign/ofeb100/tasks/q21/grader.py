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
    if not callable(getattr(mod, "audit", None)):
        raise AssertionError("audit missing")
    return _guard(mod.audit)


EXPECTED = {
    "randomized_interval_excludes_zero": {"judgement":"SUPPORTS_CONCLUSION","identification":"CAUSAL_ESTIMAND","estimate_ticks":3,"interval_ticks":[1,5],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":[]},
    "uncertainty_boundary_crosses_zero": {"judgement":"COEXISTS_WITH_CONCLUSION","identification":"CAUSAL_ESTIMAND","estimate_ticks":1,"interval_ticks":[0,2],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_CROSSES_ZERO","limitations":["CI_CROSSES_ZERO"]},
    "observational_association_only": {"judgement":"COEXISTS_WITH_CONCLUSION","identification":"ASSOCIATION_ONLY","estimate_ticks":4,"interval_ticks":[2,6],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":["OBSERVATIONAL_DESIGN"]},
    "screen_underpowered": {"judgement":"INSUFFICIENT_EVIDENCE","identification":"UNIDENTIFIED","estimate_ticks":5,"interval_ticks":[1,9],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":["DEFINITIONS_NOT_FROZEN","TOO_FEW_EVENTS","TOO_FEW_SESSIONS","SIGN_CONSISTENCY_BELOW_70_PERCENT","LOSO_NOT_POSITIVE"]},
    "multiple_testing_unadjusted": {"judgement":"INSUFFICIENT_EVIDENCE","identification":"UNIDENTIFIED","estimate_ticks":3,"interval_ticks":[1,5],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":["MULTIPLE_TESTING_NOT_CORRECTED"]}
}


def main():
    audit = load_candidate(sys.argv[1])
    base = os.path.dirname(__file__)
    for filename in sorted(os.listdir(os.path.join(base, "fixtures"))):
        if filename.endswith(".json"):
            name = filename[:-5]
            with open(os.path.join(base, "fixtures", filename), encoding="utf-8") as f:
                got = audit(json.load(f))
            if got != EXPECTED[name]:
                raise AssertionError("%s mismatch\nwant=%r\ngot=%r" % (name, EXPECTED[name], got))
    print("q21 assertions passed")


if __name__ == "__main__":
    main()
