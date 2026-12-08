#!/usr/bin/env python3
"""Assert the canonical-JSON contract, including the float 1.0 -> 1.0 case that json.dumps gets
right only when the value is a float, and the underscore-key rejection."""
import importlib.util
import os
import re
import sys

ws = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
raw = os.path.join(ws, "model_output.txt")
if not os.path.exists(raw):
    print("no output captured")
    sys.exit(1)
text = open(raw, errors="replace").read()
blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
code = max(blocks, key=len) if blocks else text
src = os.path.join(ws, "candidate.py")
open(src, "w").write(code)
spec = importlib.util.spec_from_file_location("candidate", src)
if spec is None or spec.loader is None:
    print("cannot build an import spec")
    sys.exit(1)
mod = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(mod)
except Exception as e:
    print(f"import failed: {e.__class__.__name__}: {e}")
    sys.exit(1)
if not hasattr(mod, "canonical"):
    print("no canonical() found")
    sys.exit(1)

cases = [
    # canonical() serialises the LIST, so the expected strings are list JSON
    ([{"b": 1, "a": None}], '[{"a":null,"b":1}]'),
    ([{"x": 1.0}], '[{"x":1.0}]'),
    ([{"m": [1, 2], "n": {"z": True}}], '[{"m":[1,2],"n":{"z":true}}]'),
    ([], '[]'),
]
fails = 0
for arg, want in cases:
    try:
        got = mod.canonical(arg)
    except Exception as e:
        got = f"{e.__class__.__name__}: {e}"
    good = got == want
    fails += 0 if good else 1
    print(f"canonical({arg!r}) -> {got!r} want {want!r} {'ok' if good else 'WRONG'}")
try:
    mod.canonical([{"_secret": 1}])
    print("underscore key was NOT rejected")
    fails += 1
except ValueError:
    print("underscore key rejected ok")
except Exception as e:
    print(f"raised {e.__class__.__name__}, expected ValueError")
    fails += 1
print(f"RESULT: {len(cases)+1-fails}/{len(cases)+1}")
sys.exit(0 if fails == 0 else 1)
