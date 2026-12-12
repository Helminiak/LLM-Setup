#!/usr/bin/env python3
"""Grade a protocol-conformance verdict against the vector's own expected classification.

Expected shape: {"decision": "...", "class": "...", "field": ...}. Parsing is tolerant about fences and
whitespace because the graded thing is the verdict, not the formatting.
Usage: qf_vector_verdict.py <workspace> <base64-of-expected-json>

The expectation is base64-encoded because it travels through a shell command line, and an unquoted
JSON literal loses its double quotes there. That was a real defect: every vector task failed with
json.JSONDecodeError for reasons that had nothing to do with the model.
"""
import base64
import json
import os
import re
import sys


def extract_json(text):
    blocks = re.findall(r"```(?:json)?\s*\n(.*?)```", text, re.S)
    cand = max(blocks, key=len) if blocks else text
    for m in re.finditer(r"\{.*?\}", cand, re.S):
        try:
            return json.loads(m.group(0))
        except Exception:  # noqa: BLE001
            continue
    try:
        return json.loads(cand)
    except Exception:  # noqa: BLE001
        return None


def main():
    ws = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    want = json.loads(base64.b64decode(sys.argv[2]).decode())
    raw = os.path.join(ws, "model_output.txt")
    if not os.path.exists(raw):
        print("no model output captured")
        return 1
    got = extract_json(open(raw, errors="replace").read())
    if not isinstance(got, dict):
        print("no parseable JSON verdict in the output")
        return 1
    checks = 0
    passed = 0
    for key in ("decision", "class", "field"):
        checks += 1
        g = got.get(key)
        w = want.get(key)
        if isinstance(g, str):
            g = g.strip().lower()
        if isinstance(w, str):
            w = w.strip().lower()
        if g == w:
            passed += 1
        else:
            print("%s: got %r want %r" % (key, got.get(key), want.get(key)))
    print("%d/%d assertions passed" % (passed, checks))
    return 0 if passed == checks else 1


if __name__ == "__main__":
    sys.exit(main())
