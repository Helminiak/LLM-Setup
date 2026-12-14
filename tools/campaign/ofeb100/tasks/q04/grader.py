"""Run the frozen six-argument q04 API through the shared isolated worker.

q04's frozen API takes six arguments, so the extracted candidate is wrapped
with a single-payload adapter. Only the keys named in each case's expected
object are compared, preserving the original subset-oracle semantics. A case
with "reject": true asserts that assess raises ValueError on a malformed
payload; the adapter converts ValueError into a sentinel so the per-payload
protocol continues and non-ValueError exceptions still abort as execution.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import CandidateError, IsolationError, call_out_of_process, extract_candidate

IMPORTS = [
    "copy", "math", "itertools", "functools", "collections", "dataclasses",
    "enum", "typing", "bisect", "heapq", "operator", "__future__", "abc",
    "numbers",
]
ADAPTER = (
    "\ndef __ofeb_q04_assess_payload(__payload):\n"
    "    try:\n"
    "        return assess(__payload['events'], __payload['target_side'], "
    "__payload['target_price_tick'], __payload['decision_time_ns'], "
    "__payload['min_aggressive_qty'], __payload['min_replenishment_qty'])\n"
    "    except ValueError:\n"
    "        return {'__ofeb_error__': 'ValueError'}\n"
)


def grade(directory, workdir):
    report = dict(schema="ofeb-grade/1", task=directory.name, planned=0,
                  assertions=0, failed=[])
    try:
        rows = json.loads((directory / "cases.json").read_text(encoding="utf-8"))["cases"]
        report["planned"] = len(rows)
        source = extract_candidate(workdir) + ADAPTER
        payloads = []
        for row in rows:
            payload = json.loads((directory / "fixtures" / row["fixture"]).read_text(encoding="utf-8"))
            payloads.append(json.dumps(payload, allow_nan=False))
        results = call_out_of_process(source, "__ofeb_q04_assess_payload", payloads, IMPORTS)
        for row, (_, encoded) in zip(rows, results):
            report["assertions"] += 1
            got = json.loads(encoded)
            if row.get("reject"):
                if got != {"__ofeb_error__": "ValueError"}:
                    report["failed"].append([row["name"], 1])
                continue
            if "__ofeb_error__" in got:
                report["failed"].append([row["name"], 1])
                continue
            for key, value in row["expected"].items():
                if got.get(key) != value:
                    report["failed"].append([row["name"], 1])
                    break
        if report["failed"]:
            raise CandidateError("mismatch")
        return dict(report, verdict="pass", failure=None)
    except CandidateError as exc:
        return dict(report, verdict="reject", failure=str(exc))
    except (OSError, IsolationError) as exc:
        print(str(exc), file=sys.stderr)
        return dict(report, verdict="invalid", failure="infrastructure")
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return dict(report, verdict="invalid", failure="grader")


def main():
    directory = Path(__file__).resolve().parent
    workdir = sys.argv[1] if len(sys.argv) > 1 else "."
    report = grade(directory, workdir)
    print(json.dumps(report))
    raise SystemExit({"pass": 0, "reject": 1, "invalid": 2}[report["verdict"]])


if __name__ == "__main__":
    main()
