"""Single OFEB grader/consumer contract. Only trusted graders run on the host."""
import json
from pathlib import Path
import subprocess
import sys


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def invalid(task, failure):
    return dict(schema="ofeb-grade/1", task=task, planned=0, assertions=0,
                failed=[], verdict="invalid", failure=failure)


def validate(report, tid, plan):
    """Validate counts, case identities and disposition even when replaying stored rows."""
    if (not isinstance(report, dict) or set(report) != set(invalid(tid, "grader"))
            or report["schema"] != "ofeb-grade/1" or report["task"] != tid):
        raise ValueError("invalid grade envelope")
    verdict, failure = report["verdict"], report["failure"]
    count, planned, failed = report["assertions"], report["planned"], report["failed"]
    if (not plan or type(count) is not int or type(planned) is not int
            or type(failed) is not list or len(failed) > count
            or any(type(f) is not list or len(f) != 2 or type(f[1]) is not int
                   or f not in plan for f in failed)
            or len({tuple(f) for f in failed}) != len(failed)):
        raise ValueError("invalid assertions")
    if verdict == "invalid":
        if failure not in ("grader", "infrastructure") or count or planned not in (0, len(plan)):
            raise ValueError("invalid error")
    elif planned != len(plan):
        raise ValueError("incomplete plan")
    elif verdict == "pass" and failure is None and count == planned and not failed:
        return
    elif verdict == "reject" and failure == "mismatch" and count == planned and failed:
        return
    elif not (verdict == "reject" and count == 0 and failure in
              ("artifact", "timeout", "exit", "execution", "protocol", "result_schema")):
        raise ValueError("inconsistent verdict")


def plan_for(directory, task):
    if task["check"].get("protocol") != "ofeb-grade/1":
        raise ValueError("unmigrated grader")
    rows = json.loads((directory / "cases.json").read_text(), object_pairs_hook=unique)["cases"]
    calls = {"repeat": (1, 2), "sequence": (1,)}[task.get("execution", "repeat")]
    plan = [[row["name"], i] for row in rows for i in calls]
    if not plan or len({tuple(x) for x in plan}) != len(plan):
        raise ValueError("empty or duplicate case plan")
    return plan


def check(directory, task, workdir):
    """Resolve the declared command against the trusted task path, never the artifact cwd."""
    directory = Path(directory).resolve()
    tid = directory.name
    try:
        chk = task["check"]
        if (task["id"] != "ofeb-" + tid or chk["cmd"] !=
                f"python3 tools/campaign/ofeb100/tasks/{tid}/grader.py ."
                or chk["write"]["path"] != "model_output.txt"
                or not 0 < chk["timeout"] <= 600):
            raise ValueError("invalid check")
        plan = plan_for(directory, task)
        proc = subprocess.run([sys.executable, "-ISB", directory / "grader.py", "."],
                              cwd=workdir, capture_output=True, timeout=chk["timeout"])
        report = json.loads(proc.stdout, object_pairs_hook=unique)
        validate(report, tid, plan)
        if proc.returncode != {"pass": 0, "reject": 1, "invalid": 2}[report["verdict"]]:
            raise ValueError("grade/status disagreement")
        return report
    except (OSError, subprocess.TimeoutExpired):
        return invalid(tid, "infrastructure")
    except (ValueError, TypeError, KeyError, RecursionError):
        return invalid(tid, "grader")
