#!/usr/bin/env python3
"""Validate the machine-readable records that decide what a lane runs.

`registry/qwen4-capabilities.json` documents a lifecycle and a dispatch rule, and
`profiles/*.json` describe runtime configurations. Nothing enforced either, so a status typo, a
duplicate id, or a profile pointing at a successor that no longer exists would be discovered by
whatever consumed it — usually a GPU run.

    python3 tools/registry/validate.py [--registry PATH] [--profiles DIR] [--json]

Prints one JSON object when --json is given:
    {"ok": <bool>, "problems": [{"scope": "registry"|"profile", "id": <str>, "field": <str>,
                                 "problem": "<code>"}]}

Problem codes:
    missing    a required key is absent or empty
    type       wrong JSON type (schema_version must be int; names/status/api_url must be str)
    status     a candidate's status is not one of the declared lifecycle states
    duplicate  two candidates share an id
    lineage    a candidate's base_lineage is not the registry's base_model
    category   QUALIFIED or PRODUCTION without approved_task_categories (the dispatch rule)
    successor  a profile's successor_profile does not exist relative to the repository root

Exit 0 when ok, 1 when there are problems, 2 on unreadable input.
"""
import argparse
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DISPATCHABLE = {"QUALIFIED", "PRODUCTION"}
STATUS_RE = re.compile(r"^[a-z0-9_]+$")


def _prob(scope, cid, field, code):
    return {"scope": scope, "id": cid, "field": field, "problem": code}


def validate_registry(path):
    problems = []
    try:
        d = json.load(open(path))
    except Exception as e:
        return [_prob("registry", os.path.basename(path), "<file>", "missing")], str(e)
    if not isinstance(d, dict):
        return [_prob("registry", os.path.basename(path), "<file>", "type")], None
    if not isinstance(d.get("schema"), int):
        problems.append(_prob("registry", "<registry>", "schema", "type"))
    states = d.get("lifecycle_states")
    if not (isinstance(states, list) and states and all(isinstance(s, str) for s in states)):
        problems.append(_prob("registry", "<registry>", "lifecycle_states", "type"))
        states = []
    base = d.get("base_model")
    if not (isinstance(base, str) and base.strip()):
        problems.append(_prob("registry", "<registry>", "base_model", "missing"))

    seen = set()
    cands = d.get("candidates")
    if not isinstance(cands, list):
        problems.append(_prob("registry", "<registry>", "candidates", "type"))
        return problems, None
    for c in cands:
        cid = c.get("id") if isinstance(c, dict) else None
        if not (isinstance(cid, str) and cid.strip()):
            problems.append(_prob("registry", "<candidate>", "id", "missing"))
            continue
        if cid in seen:
            problems.append(_prob("registry", cid, "id", "duplicate"))
        seen.add(cid)
        status = c.get("status")
        if status not in states:
            problems.append(_prob("registry", cid, "status", "status"))
        if isinstance(base, str) and c.get("base_lineage") != base:
            problems.append(_prob("registry", cid, "base_lineage", "lineage"))
        if status in DISPATCHABLE:
            cats = c.get("approved_task_categories")
            ok_cats = (isinstance(cats, list) and cats
                       and all(isinstance(s, str) and s.strip() for s in cats))
            if not ok_cats:
                problems.append(_prob("registry", cid, "approved_task_categories", "category"))
    return problems, None


def validate_profile(path, repo_root=None):
    problems = []
    name = os.path.basename(path)
    try:
        p = json.load(open(path))
    except Exception:
        return [_prob("profile", name, "<file>", "missing")]
    if not isinstance(p, dict):
        return [_prob("profile", name, "<file>", "type")]
    if not isinstance(p.get("schema_version"), int):
        problems.append(_prob("profile", name, "schema_version", "type"))
    # required keys are those every profile actually carries; the lifecycle word differs by
    # generation (status on v2, usage_status on the legacy rollback profile), so accept either
    for key in ("name", "api_url"):
        v = p.get(key)
        if not (isinstance(v, str) and v.strip()):
            problems.append(_prob("profile", name, key, "missing"))
    for key in ("status", "usage_status"):
        st = p.get(key)
        if st is None:
            continue
        if not (isinstance(st, str) and st.strip()):
            problems.append(_prob("profile", name, key, "type"))
        elif not STATUS_RE.match(st):
            problems.append(_prob("profile", name, key, "type"))
    succ = p.get("successor_profile")
    if succ is not None:
        if not (isinstance(succ, str) and succ.strip()):
            problems.append(_prob("profile", name, "successor_profile", "type"))
        elif not os.path.exists(os.path.join(repo_root or REPO, succ)):
            problems.append(_prob("profile", name, "successor_profile", "successor"))
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--registry", default=os.path.join(REPO, "registry", "qwen4-capabilities.json"))
    ap.add_argument("--profiles", default=os.path.join(REPO, "profiles"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    problems, err = validate_registry(a.registry)
    if err:
        print(f"cannot read registry {a.registry}: {err}", file=sys.stderr)
        print(json.dumps({"ok": False, "problems": problems}))
        return 2
    pdir = a.profiles
    # successor_profile paths are repository-relative; resolve them against the profiles directory's
    # parent rather than against wherever this file happens to live
    repo_root = os.path.dirname(os.path.abspath(pdir))
    if os.path.isdir(pdir):
        for f in sorted(os.listdir(pdir)):
            if f.endswith(".json"):
                problems.extend(validate_profile(os.path.join(pdir, f), repo_root))
    else:
        problems.append(_prob("profile", pdir, "<dir>", "missing"))

    ok = not problems
    if a.json:
        print(json.dumps({"ok": ok, "problems": problems}))
    else:
        print(f"registry: {a.registry}")
        print(f"profiles: {pdir}")
        print(f"problems: {len(problems)}")
        for pr in problems:
            print(f"  {pr['scope']:<8} {pr['id']:<40} {pr['field']:<26} {pr['problem']}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
