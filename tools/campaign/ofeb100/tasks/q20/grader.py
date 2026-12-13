"""Q20 repeat grader. Only the parent has an assertion plan and expected results."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import ofeb_harness as harness
from protocol import invalid, unique

IMPORTS = ["collections", "copy", "dataclasses", "enum", "functools", "itertools",
           "math", "operator", "statistics", "typing", "bisect", "heapq", "fractions"]
ADAPTER = """

def _ofeb_q20_call(payload):
    return solve(**payload)
"""


def mac_worker():
    # macOS lacks Linux namespaces and has different address-space limits.
    import contextlib
    import resource
    from ofeb_child import candidate, native

    for kind, limit in [(resource.RLIMIT_CPU, 6), (resource.RLIMIT_FSIZE, 4 << 20),
                        (resource.RLIMIT_NOFILE, 32), (resource.RLIMIT_CORE, 0),
                        (resource.RLIMIT_NPROC, 0)]:
        resource.setrlimit(kind, (limit, limit))
    channel = sys.stdout
    source = Path("candidate.py").read_text()
    violations = []
    with contextlib.redirect_stdout(sys.stderr):
        fn = candidate(source, "_ofeb_q20_call", IMPORTS, violations)
        for line in sys.stdin:
            value = fn(json.loads(line))
            if violations or not native(value):
                raise ValueError("invalid submission")
            print(json.dumps(value), file=channel)
    print("DONE", file=channel)


def run_mac(source, inputs):
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryFile() as out:
        Path(tmp, "candidate.py").write_text(source)
        proc = subprocess.run([sys.executable, "-ISB", __file__, "--worker"],
                              input="".join(x + "\n" for x in inputs).encode(),
                              cwd=tmp, env={}, stdout=out, stderr=subprocess.DEVNULL,
                              timeout=12)
        out.seek(0)
        lines = out.read(4 << 20).splitlines()
    if proc.returncode or not lines or lines[-1] != b"DONE":
        raise harness.CandidateError("exit")
    if len(lines) != len(inputs) + 1:
        raise harness.CandidateError("protocol")
    results = []
    for line in lines[:-1]:
        try:
            value = json.loads(line, object_pairs_hook=unique)
            if type(value) is not dict:
                raise harness.CandidateError("result_schema")
            results.append((set(value), json.dumps(value, sort_keys=True, allow_nan=False)))
        except (ValueError, RecursionError):
            raise harness.CandidateError("protocol") from None
    return results


def grade(workdir):
    plan = [(name, i, payload, want)
            for name, payload, want in harness.cases(HERE, None, None)
            for i in (1, 2)]
    report = dict(schema="ofeb-grade/1", task="q20", planned=len(plan),
                  assertions=0, failed=[])
    try:
        source = harness.extract_candidate(workdir)
        if "```" in source:
            raise harness.CandidateError("artifact")
        inputs = [row[2] for row in plan]
        if sys.platform == "darwin":
            results = run_mac(source + ADAPTER, inputs)
        else:
            results = harness.call_out_of_process(source + ADAPTER, "_ofeb_q20_call",
                                                  inputs, IMPORTS)
        if len(results) != len(plan):
            raise harness.CandidateError("protocol")
        # Short abstentions and full ledgers have different valid key sets.
        for (name, call, _, expected), actual in zip(plan, results):
            report["assertions"] += 1
            if actual != expected:
                report["failed"].append([name, call])
        if report["failed"]:
            raise harness.CandidateError("mismatch")
        return dict(report, verdict="pass", failure=None)
    except harness.CandidateError as exc:
        return dict(report, verdict="reject", failure=str(exc))
    except subprocess.TimeoutExpired:
        return dict(report, verdict="reject", failure="timeout")


if __name__ == "__main__":
    if sys.argv[1] == "--worker":
        mac_worker()
    else:
        try:
            result = grade(sys.argv[1])
        except (OSError, harness.IsolationError):
            result = invalid("q20", "infrastructure")
        except Exception:
            result = invalid("q20", "grader")
        print(json.dumps(result))
        sys.exit({"pass": 0, "reject": 1, "invalid": 2}[result["verdict"]])
