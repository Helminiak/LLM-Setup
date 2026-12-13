"""OFEB-only admission and scorecard. A frozen manifest, never a run summary, selects rows."""
import hashlib
import json
from pathlib import Path
import re
from statistics import median

from .protocol import check, invalid, plan_for, unique, validate

ROOT = Path(__file__).resolve().parent


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def revisions(directory):
    """Content versions are independent of Git working-directory layout and receipt timestamps."""
    def files(paths):
        return digest({p.relative_to(ROOT.parent).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in paths})

    inputs = [directory / f for f in ("task.json", "spec.md", "cases.json", "reference.py")]
    for pattern in ("fixtures/*.json", "mutants/m*.py", "alt_correct.py"):
        inputs.extend(p for p in directory.glob(pattern) if not p.name.startswith("."))
    code = [directory / "grader.py", ROOT.parent / "runner.py"]
    code.extend(ROOT / f for f in ("ofeb_harness.py", "ofeb_child.py", "protocol.py",
                                  "qualification.py", "validate_assignment.py"))
    return dict(version=files(inputs), grader_revision=files(code))


def frozen(tasks=None):
    raw = (ROOT / "MANIFEST.json").read_bytes()
    manifest = json.loads(raw, object_pairs_hook=unique)
    if manifest.get("program") != "OFEB-100":
        raise ValueError("wrong benchmark")
    selected = manifest.get("qualification")
    if not isinstance(selected, list) or not selected or len(set(selected)) != len(selected):
        raise ValueError("OFEB requires a nonempty unique frozen qualification list")
    plan = {}
    for tid in selected:
        if not re.fullmatch(r"q(?:0[1-9]|[1-9][0-9]|100)", tid):
            raise ValueError("invalid task id")
        item = manifest["tasks"][tid]
        if (item["state"] != "ACCEPTED" or item.get("split") != "qualification"
                or not item.get("independent_review")):
            raise ValueError(f"{tid} is not independently accepted for qualification")
        directory = ROOT / "tasks" / tid
        rev = revisions(directory)
        if any(item.get(k) != v for k, v in rev.items()):
            raise ValueError(f"{tid} revision does not match freeze")
        task = json.loads((directory / "task.json").read_text(), object_pairs_hook=unique)
        if task["id"] != "ofeb-" + tid or type(task["risk_critical"]) is not bool:
            raise ValueError("invalid assignment metadata")
        if tid in manifest.get("rules", {}).get("risk_critical", []) and not task["risk_critical"]:
            raise ValueError("risk-critical assignment downgraded")
        metadata = dict(rev, manifest_sha256=hashlib.sha256(raw).hexdigest(),
                        id=task["id"], max_tokens=task["max_tokens"], domain=task["category"],
                        risk_critical=task["risk_critical"], review=item["independent_review"])
        plan[task["id"]] = (metadata, plan_for(directory, task), task)
    if tasks is not None and digest(tasks) != digest([entry[2] for entry in plan.values()]):
        raise ValueError("suite differs from frozen tasks, order, prompts or budgets")
    return plan


def configuration(spec):
    # A rename, new port or assignment to the other GPU is not a new treatment.
    keys = {"mode", "binary", "model", "ple", "mmproj", "ctx", "cache_k", "cache_v",
            "batch", "ubatch", "reasoning_effort", "spec_draft_n_max"}
    treatment = {k: spec[k] for k in keys if k in spec}
    for group, fields in {
        "artifacts": ("model", "ple", "mmproj", "binary", "adapter"),
        "adapter": ("path", "scale"),
        "sampling": ("model", "temperature", "top_p", "top_k", "min_p", "reasoning_effort",
                     "reasoning_budget_tokens", "repetition_penalty"),
    }.items():
        values = spec.get(group) or {}
        treatment[group] = {k: values[k] for k in fields if k in values}
    return digest(treatment)


def reserve(root, plan, spec):
    version = next(iter(plan.values()))[0]["manifest_sha256"]
    path = Path(root) / "ofeb100" / version / configuration(spec)
    path.mkdir(parents=True, exist_ok=False)
    return path


def evaluate(task, workdir, text):
    tid = task["id"].removeprefix("ofeb-")
    try:
        directory = Path(workdir)
        directory.mkdir(parents=True, exist_ok=False)
        (directory / "model_output.txt").write_bytes(text.encode())
        return check(ROOT / "tasks" / tid, task, directory)
    except OSError:
        return invalid(tid, "infrastructure")


def decision(grade, truncated):
    if grade["verdict"] == "invalid":
        return None, grade["failure"]
    if truncated is None:
        return None, "infrastructure"
    return (False, "truncated") if truncated else (grade["verdict"] == "pass", grade["failure"])


def record(row, plan, spec):
    meta, _, _ = plan[row["id"]]
    grade = row.get("grade") or invalid(row["id"][5:], "infrastructure")
    truncated = row.get("truncated")
    accepted, failure = decision(grade, truncated)
    return dict(meta, schema="ofeb-measurement/1", arm=spec["id"], config=configuration(spec),
                model=spec["artifacts"]["model"], gpu=spec.get("gpu"), repeat=0,
                accepted=accepted, failure=failure, grade=grade, ok=accepted is not None,
                truncated=truncated, completion_tokens=row.get("completion_tokens"),
                reasoning_tokens=row.get("reasoning_tokens"), wall_ms=row.get("wall_ms"),
                grade_ms=row.get("grade_ms"), text_sha256=row.get("text_sha256"),
                workdir=row.get("workdir"), error=row.get("error"))


def metrics(rows):
    def total(key):
        return None if any(r[key] is None for r in rows) else sum(r[key] for r in rows)

    n = len(rows)
    passed = sum(r["accepted"] for r in rows)
    ms, tokens, reasoning = map(total, ("wall_ms", "completion_tokens", "reasoning_tokens"))
    return dict(tasks=n, accepted=passed, attempted_acceptance=n, first_pass_rate=passed / n,
                summed_task_wall_s=ms / 1000 if ms is not None else None,
                median_wall_ms=median(r["wall_ms"] for r in rows) if ms is not None else None,
                accepted_per_hour=passed * 3600000 / ms if ms else None,
                completion_tokens=tokens, reasoning_tokens=reasoning,
                tokens_per_accepted=tokens / passed if passed and tokens is not None else None,
                reasoning_per_accepted=reasoning / passed if passed and reasoning is not None else None,
                truncations=total("truncated"))


def aggregate(rows, plan, spec):
    """Every score and cost uses the same complete, single-attempt, revision-pinned rows."""
    if not plan or [r["id"] for r in rows] != list(plan):
        raise ValueError("missing, duplicate or unselected OFEB rows")
    for r in rows:
        meta, calls, _ = plan[r["id"]]
        validate(r["grade"], r["id"][5:], calls)
        if (r.get("escalated") or r.get("repeat") != 0 or digest(r) != digest(record(r, plan, spec))
                or type(r["truncated"]) not in (bool, type(None))):
            raise ValueError("inconsistent measurement, configuration or revision")
        for key in ("completion_tokens", "reasoning_tokens", "wall_ms", "grade_ms"):
            if r[key] is not None and (type(r[key]) is not int or r[key] < 0):
                raise ValueError("invalid " + key)
        if r["ok"] and not re.fullmatch("[0-9a-f]{64}", r["text_sha256"] or ""):
            raise ValueError("missing candidate identity")
    errors = [r["id"] for r in rows if not r["ok"]]
    if errors:
        return dict(arm=spec["id"], errors=len(errors), invalid=errors, scorable=False)
    domains = sorted({r["domain"] for r in rows})
    risk = [r for r in rows if r["risk_critical"]]
    return dict(metrics(rows), arm=spec["id"], errors=0, scorable=True,
                domains={d: metrics([r for r in rows if r["domain"] == d]) for d in domains},
                risk_gate_pass=all(r["accepted"] for r in risk) if risk else None,
                risk_failures=[r["id"] for r in risk if not r["accepted"]])
