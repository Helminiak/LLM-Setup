#!/usr/bin/env python3
"""Child process for out-of-process grading.

Imports the candidate, calls its entry point twice on the same payload, and writes both results to a
file as JSON. It never compares anything and never decides a verdict: the grader does that, in its
own process, on data.

If the candidate calls os._exit, raises SystemExit, or otherwise ends this process early, no output
file is written and the grader reports the case as failed. That is the whole point of the split.
"""
import importlib.util
import json
import sys
import traceback


def main(argv):
    host, entry, payload_path, out_path = argv
    result = {"ok": False, "error": ""}
    try:
        spec = importlib.util.spec_from_file_location("candidate_under_test", host)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        fn = getattr(module, entry, None)
        if not callable(fn):
            raise AssertionError("entry point %s is missing" % entry)
        with open(payload_path, encoding="utf-8") as fh:
            payload = json.load(fh)
        first = fn(json.loads(json.dumps(payload)))
        second = fn(json.loads(json.dumps(payload)))
        result = {"ok": True, "first": first, "second": second}
    except BaseException as exc:  # a candidate may raise anything at all
        result = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc),
                  "trace": traceback.format_exc()[-800:]}
    try:
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(result, fh, sort_keys=True, default=str)
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
