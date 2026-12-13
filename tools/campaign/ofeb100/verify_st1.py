#!/usr/bin/env python3
"""CPU-only integration sweep. Run from any cwd. Does not change task receipts."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from protocol import check

ROOT = Path(__file__).resolve().parent


def verify(tid):
    directory = ROOT / "tasks" / tid
    task = json.loads((directory / "task.json").read_text())
    proc = subprocess.run([sys.executable, "-B", ROOT / "validate_assignment.py", tid, "--json"],
                          capture_output=True, timeout=120)
    result = json.loads(proc.stdout)
    checks = {c["name"]: c for c in result["checks"]}
    reference = checks["REFERENCE PASS"]["detail"]
    mutants = [c for name, c in checks.items() if name.startswith("MUTANT ")]
    failed = [k for k, c in checks.items() if not c["pass"] and k != "VALIDATED"]
    # Preserve the outstanding reference-import defects. Never turn them into mutation kills.
    unresolved = []
    for m in mutants:
        source = directory / "mutants" / (m["name"].split()[1] + ".py")
        if (tid in ("q27", "q28") and "from reference import " in source.read_text()
                and m["detail"]["failure"] == "execution" and m["detail"]["assertions"] == 0):
            unresolved.append(m["name"])
    if (failed != unresolved or proc.returncode != int(bool(failed))
            or result["ok"] != (not failed) or not checks["ALT PASS"]["pass"]):
        raise RuntimeError((tid, [checks[k] for k in failed], proc.stderr[:200]))
    entry = re.search(r'run_cases\(__file__, \w+, "(\w+)"', (directory / "grader.py").read_text())[1]
    probes = {}
    with tempfile.TemporaryDirectory(prefix="ofeb exit ") as wd:
        for name, code, failure in (
            ("SystemExit", "raise SystemExit(0)", "execution"),
            ("os._exit", "import collections; collections._sys.modules['os']._exit(0)", "exit"),
        ):
            for phase, body in (("load", code), ("call", f"def {entry}(payload): {code}")):
                Path(wd, "model_output.txt").write_text(f"```python\n{body}\n```\n")
                report = check(directory, task, wd)
                if (report["verdict"], report["failure"], report["assertions"]) != ("reject", failure, 0):
                    raise RuntimeError((tid, name, phase, report))
                probes[name + "/" + phase] = failure
    return dict(task=tid, reference=reference["assertions"],
                alternative=checks["ALT PASS"]["detail"]["assertions"],
                mechanical=result["ok"], exits=probes,
                mutants={m["name"].split()[1]: m["detail"]["failure"] for m in mutants})


if __name__ == "__main__":
    for index in range(21, 41):
        print(json.dumps(verify("q%d" % index), sort_keys=True), flush=True)
