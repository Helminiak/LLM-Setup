"""Trusted OFEB grader. Build a complete plan before starting the isolated candidate."""
import json
import os
import select
from pathlib import Path
import re
import subprocess
import sys
import time

if __package__:
    from .protocol import invalid, unique
else:
    from protocol import invalid, unique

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
    deadline = time.monotonic() + timeout
    ready = False
    remaining = 4 << 20

    def wait(readers, writers):
        delay = deadline - time.monotonic()
        if delay <= 0 or not any(select.select(readers, writers, [], delay)):
            raise subprocess.TimeoutExpired(cmd, timeout)

    def send(line):
        data = memoryview((line + "\n").encode())
        while data:
            wait([], [proc.stdin])
            data = data[os.write(proc.stdin.fileno(), data[:select.PIPE_BUF]):]

    def receive():
        nonlocal remaining
        line = bytearray()
        while True:
            wait([proc.stdout], [])
            # Never consume candidate bytes before recording the startup marker.
            size = 65536 if ready else len(b"READY\n") - len(line)
            if not size:
                raise CandidateError("protocol")
            chunk = os.read(proc.stdout.fileno(), min(size, remaining + 1))
            if not chunk:
                raise EOFError
            remaining -= len(chunk)
            if remaining < 0:
                raise CandidateError("protocol")
            line.extend(chunk)
            if b"\n" in chunk:
                break
        if line.startswith(b"ERROR "):
            raise CandidateError("execution")
        if line.count(b"\n") != 1 or not line.endswith(b"\n"):
            raise CandidateError("protocol")
        return line[:-1]

    with subprocess.Popen(cmd, env={}, cwd="/", stdin=subprocess.PIPE, bufsize=0,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        try:
            send(header)
            if receive() != b"READY":
                raise IsolationError("worker startup failed")
            ready = True
            if receive() != b"LOADED":
                raise CandidateError("protocol")
            results = []
            for payload in inputs:
                send(payload)
                line = receive()
                try:
                    value = json.loads(line, object_pairs_hook=unique)
                    if type(value) is not dict:
                        raise CandidateError("result_schema")
                    results.append((set(value), json.dumps(value, sort_keys=True, allow_nan=False)))
                except (ValueError, RecursionError):
                    raise CandidateError("protocol") from None
            proc.stdin.close()
            if receive() != b"DONE":
                raise CandidateError("protocol")
            wait([proc.stdout], [])
            if os.read(proc.stdout.fileno(), 1):
                raise CandidateError("protocol")
            if proc.wait(timeout=deadline - time.monotonic()):
                raise CandidateError("exit")
        except (EOFError, OSError, subprocess.TimeoutExpired, CandidateError) as exc:
            if not ready:
                raise IsolationError("isolation or worker startup failed") from exc
            if isinstance(exc, CandidateError):
                raise
            reason = "timeout" if isinstance(exc, subprocess.TimeoutExpired) else "exit"
            raise CandidateError(reason) from exc
        finally:
            if proc.poll() is None:
                proc.kill()
    return results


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
    if task.get("check", {}).get("protocol") != "ofeb-grade/1":
        report = invalid(directory.name, "grader")
    else:
        report = grade(directory, workdir or sys.argv[1], expected, entry,
                       mode=task.get("execution", "repeat"), **options)
    print(json.dumps(report))
    raise SystemExit({"pass": 0, "reject": 1, "invalid": 2}[report["verdict"]])
