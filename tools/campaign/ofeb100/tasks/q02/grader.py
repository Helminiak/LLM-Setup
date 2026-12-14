"""Run the frozen three-argument q02 API through the shared isolated worker.

The shared worker calls a task entry point with one payload dictionary. q02's
frozen API takes (events, snapshots, decision_time_ns), so this grader wraps the
extracted candidate with a single-argument adapter and delegates the complete
plan, isolation, comparison and envelope to ofeb_harness.grade.
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import CandidateError, extract_candidate, grade

IMPORTS = [
    "__future__", "copy", "math", "itertools", "functools", "collections",
    "dataclasses", "enum", "typing", "bisect", "heapq", "operator",
    "abc", "numbers",
]
ADAPTER = (
    "\ndef __ofeb_q02_solve_payload(__payload):\n"
    "    return solve(__payload['events'], __payload['snapshots'], "
    "__payload['decision_time_ns'])\n"
)


def main():
    directory = Path(__file__).resolve().parent
    task = json.loads((directory / "task.json").read_text())
    workdir = sys.argv[1] if len(sys.argv) > 1 else "."
    with tempfile.TemporaryDirectory(prefix="q02-grade-") as tmp:
        staged = Path(tmp) / "model_output.txt"
        try:
            source = extract_candidate(workdir)
        except CandidateError:
            staged.write_text((Path(workdir) / "model_output.txt").read_text(encoding="utf-8"),
                              encoding="utf-8")
            report = grade(directory, tmp, None, "solve",
                           mode=task.get("execution", "repeat"), imports=IMPORTS)
        except Exception:
            staged.write_text((Path(workdir) / "model_output.txt").read_text(encoding="utf-8"),
                              encoding="utf-8")
            report = grade(directory, tmp, None, "solve",
                           mode=task.get("execution", "repeat"), imports=IMPORTS)
        else:
            wrapped = source + ADAPTER
            staged.write_text("```python\n" + wrapped.rstrip("\n") + "\n```\n", encoding="utf-8")
            report = grade(directory, tmp, None, "__ofeb_q02_solve_payload",
                           mode=task.get("execution", "repeat"), imports=IMPORTS)
    print(json.dumps(report))
    raise SystemExit({"pass": 0, "reject": 1, "invalid": 2}[report["verdict"]])


if __name__ == "__main__":
    main()
