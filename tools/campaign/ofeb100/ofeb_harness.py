"""Trusted OFEB grader. Build a complete plan before starting the isolated candidate."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

if __package__:
    from .protocol import unique
else:
    from protocol import unique

CHILD = Path(__file__).resolve().with_name("ofeb_child.py")
FENCE = re.compile(r"\s*```python[ \t]*\n(.*?)\n```[ \t]*\s*", re.S)


class CandidateError(Exception):
    pass


class IsolationError(Exception):
    pass


def extract_candidate(workdir):
    text = (Path(workdir) / "model_output.txt").read_text(encoding="utf-8")
    match = FENCE.fullmatch(text)
    if not match:
        raise CandidateError("artifact")
    return match[1]


def cases(task, expected, scenarios):
    """Three existing oracle formats: function, fixture-stem map, literal case key."""
    rows = json.loads((task / "cases.json").read_text(), object_pairs_hook=unique)["cases"]
    names = [r["name"] for r in rows]
    if not names or len(set(names)) != len(names):
        raise ValueError("empty or duplicate case names")
    if scenarios:
        data = json.loads((task / "fixtures/scenarios.json").read_text(), object_pairs_hook=unique)
        if set(data) != {r[scenarios] for r in rows}:
            raise ValueError("unreconciled scenario keys")
    else:
        files = {p for p in (task / "fixtures").glob("*.json") if not p.name.startswith(".")}
        if {task / r["fixture"] for r in rows} != files:
            raise ValueError("unreconciled fixture files")
    for row in rows:
        if scenarios:
            payload = data[row[scenarios]]
        else:
            path = task / row["fixture"]
            payload = json.loads(path.read_text(), object_pairs_hook=unique)
        encoded = json.dumps(payload, allow_nan=False)
        if callable(expected):
            want = expected(payload)
        elif expected is not None:
            want = expected[path.stem]
        else:
            want = row["expected"]
        if type(want) is not dict or not want or not all(type(k) is str for k in want):
            raise ValueError("missing structured oracle")
        yield row["name"], encoded, (set(want), json.dumps(want, sort_keys=True, allow_nan=False))


def call_out_of_process(source, entry, inputs, imports, timeout=12):
    # P7 isolation, narrowed to runtime libraries, Python and the input-only bridge.
    cmd = ["/usr/bin/bwrap", "--unshare-all", "--new-session", "--die-with-parent",
           "--cap-drop", "ALL", "--ro-bind", "/usr/lib", "/usr/lib",
           "--ro-bind", "/usr/lib64", "/usr/lib64", "--symlink", "usr/lib", "/lib",
           "--symlink", "usr/lib64", "/lib64", "--ro-bind", "/usr/bin/python3", "/usr/bin/python3",
           "--ro-bind", str(CHILD), "/worker.py", "--remount-ro", "/", "--clearenv",
           "--setenv", "PYTHONHASHSEED", "0", "/usr/bin/python3", "-BPsS", "/worker.py"]
    header = json.dumps([source, entry, imports])
    request = ("\n".join([header, *inputs]) + "\n").encode()
    # Regular file so RLIMIT_FSIZE bounds even raw writes. No candidate log is parsed as a grade.
    with tempfile.TemporaryFile() as output:
        try:
            proc = subprocess.run(cmd, input=request, env={}, cwd="/", timeout=timeout,
                                  stdout=output, stderr=subprocess.DEVNULL)
        except subprocess.TimeoutExpired as exc:
            output.seek(0)
            if output.read(6) == b"READY\n":
                raise CandidateError("timeout") from exc
            raise
        output.seek(0)
        lines = output.read(4 << 20).splitlines()
    if not lines or lines[0] != b"READY":
        raise IsolationError("isolation or worker startup failed")
    if proc.returncode or lines[-1] != b"DONE":
        raise CandidateError("execution" if lines[-1].startswith(b"ERROR ") else "exit")
    if len(lines) != len(inputs) + 2:
        raise CandidateError("protocol")
    try:
        values = [json.loads(line, object_pairs_hook=unique) for line in lines[1:-1]]
        if any(type(v) is not dict for v in values):
            raise CandidateError("result_schema")
        return [(set(v), json.dumps(v, sort_keys=True, allow_nan=False)) for v in values]
    except (ValueError, RecursionError):
        raise CandidateError("protocol") from None


def grade(task, workdir, expected, entry, *, scenarios=None, imports=None, mode="repeat"):
    """repeat: two fresh inputs per case. sequence: once per step in one shared module."""
    report = dict(schema="ofeb-grade/1", task=task.name, planned=0, assertions=0, failed=[])
    try:
        repeats = {"repeat": 2, "sequence": 1}[mode]
        plan = [(name, i + 1, payload, want)
                for name, payload, want in cases(task, expected, scenarios)
                for i in range(repeats)]
        report["planned"] = len(plan)
        results = call_out_of_process(extract_candidate(workdir), entry,
                                      [row[2] for row in plan], imports)
        if any(got[0] != row[3][0] for row, got in zip(plan, results, strict=True)):
            raise CandidateError("result_schema")
        for (case, call, _, want), got in zip(plan, results, strict=True):
            report["assertions"] += 1
            if got != want:
                report["failed"].append([case, call])
        if report["failed"]:
            raise CandidateError("mismatch")
        return dict(report, verdict="pass", failure=None)
    except CandidateError as exc:
        return dict(report, verdict="reject", failure=str(exc))
    except (OSError, subprocess.SubprocessError, IsolationError) as exc:
        print(str(exc), file=sys.stderr)
        return dict(report, verdict="invalid", failure="infrastructure")
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return dict(report, verdict="invalid", failure="grader")


def run_cases(grader_file, expected, entry, workdir=None, **options):
    directory = Path(grader_file).resolve().parent
    task = json.loads((directory / "task.json").read_text(), object_pairs_hook=unique)
    report = grade(directory, workdir or sys.argv[1], expected, entry,
                   mode=task.get("execution", "repeat"), **options)
    print(json.dumps(report))
    raise SystemExit({"pass": 0, "reject": 1, "invalid": 2}[report["verdict"]])
