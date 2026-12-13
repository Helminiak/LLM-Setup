#!/usr/bin/env python3
"""Out-of-process grading for OFEB-100.

Why this exists: a candidate that calls `os._exit(0)` or `raise SystemExit(0)` while being imported
ends the grader process with status 0 before any comparison happens, and a harness that reads only
the exit status reports that as a pass. Wrapping the entry point catches SystemExit but not
`os._exit`, and an import allowlist cannot be relied on to keep `os` out of reach.

So the candidate no longer runs inside the grader. A child process imports it, calls the entry point
twice on the same payload, and writes the two results to a file as data. If the candidate kills that
child, no file appears and the case fails. The grader keeps its own oracle and does the comparing,
in its own process, on values it has already validated as JSON rather than on objects a candidate
could have rewritten underneath it.
"""
import json
import os
import subprocess
import sys
import tempfile

CHILD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ofeb_child.py")


def extract_candidate(workdir):
    path = os.path.join(workdir, "model_output.txt")
    text = open(path, encoding="utf-8").read()
    if text.count("```python") != 1 or text.count("```") != 2:
        raise AssertionError("artifact must be one python fence")
    body = text.split("```python", 1)[1].split("```", 1)[0]
    source = os.path.join(workdir, "candidate_module.py")
    with open(source, "w", encoding="utf-8") as fh:
        fh.write(body)
    return source


def cases(task_dir):
    """Fixture payloads in a stable order, from cases.json when it names them, else the directory."""
    spec = os.path.join(task_dir, "cases.json")
    listed = []
    try:
        data = json.load(open(spec, encoding="utf-8"))
        for case in data.get("cases", []):
            fixture = case.get("fixture")
            if fixture:
                listed.append((case.get("name") or os.path.basename(fixture), fixture))
    except (OSError, ValueError):
        listed = []
    if listed:
        return [(name, os.path.join(task_dir, rel)) for name, rel in listed]
    base = os.path.join(task_dir, "fixtures")
    return [(name, os.path.join(base, name))
            for name in sorted(os.listdir(base)) if name.endswith(".json")]


def call_out_of_process(host, entry, payload, timeout=120):
    """Run the candidate twice in a child and return both results as plain data."""
    with tempfile.TemporaryDirectory() as tmp:
        payload_path = os.path.join(tmp, "payload.json")
        out_path = os.path.join(tmp, "out.json")
        with open(payload_path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        proc = subprocess.run([sys.executable, "-I", "-S", CHILD, host, entry,
                               payload_path, out_path],
                              capture_output=True, text=True, timeout=timeout)
        if not os.path.exists(out_path):
            raise AssertionError("candidate produced no result: the process ended without "
                                 "returning data (exit %s)" % proc.returncode)
        try:
            data = json.load(open(out_path, encoding="utf-8"))
        except ValueError:
            raise AssertionError("candidate result was not valid data")
    if not data.get("ok"):
        raise AssertionError("candidate failed: %s" % (data.get("error") or "unknown error"))
    return data["first"], data["second"]


def run_cases(grader_file, expected, entry, workdir=None):
    task_dir = os.path.dirname(os.path.abspath(grader_file))
    workdir = workdir or (sys.argv[1] if len(sys.argv) > 1 else ".")
    host = extract_candidate(workdir)
    checked = 0
    for name, fixture in cases(task_dir):
        payload = json.load(open(fixture, encoding="utf-8"))
        first, second = call_out_of_process(host, entry, payload)
        if first != second:
            raise AssertionError("%s: the second identical call returned a different result" % name)
        want = expected(payload)
        if first != want:
            raise AssertionError("%s mismatch\nwant=%r\ngot=%r" % (name, want, first))
        checked += 1
    if not checked:
        raise AssertionError("no cases were graded")
    print("graded %d cases out of process; second identical call compared" % checked)
