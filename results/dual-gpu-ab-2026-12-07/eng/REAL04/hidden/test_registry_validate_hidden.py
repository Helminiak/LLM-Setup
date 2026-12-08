#!/usr/bin/env python3
"""Hidden acceptance for REAL-04 — registry and profile validator.

    WORKER_WS=<dir> python3 test_registry_validate_hidden.py

Candidate must be <WORKER_WS>/validate.py and support:

    python3 validate.py [--registry PATH] [--profiles DIR] [--json]

printing one JSON object: {"ok": <bool>, "problems": [{"scope","id","field","problem"}]}

Codes: missing, type, status, duplicate, lineage, category, successor.

Every violation below is crafted from the real registry, so the assertions run against the data shapes
production actually has.
"""
import copy
import json
import os
import subprocess
import sys
import tempfile

WS = os.environ.get("WORKER_WS", os.path.dirname(os.path.abspath(__file__)))
REPO = "/home/joe/LLM-Setup"
REG = os.path.join(REPO, "registry", "qwen4-capabilities.json")
PROFILES = os.path.join(REPO, "profiles")
CANDIDATE = os.path.join(WS, "validate.py")
EXPECTED_CHECKS = 13

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(f"{'PASS' if cond else 'FAIL'} {name:50} {detail}")


def run(reg=REG, profiles=PROFILES, extra=()):
    p = subprocess.run([sys.executable, CANDIDATE, "--registry", reg, "--profiles", profiles,
                        "--json", *extra], capture_output=True, text=True, timeout=180,
                       env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    rep = None
    try:
        rep = json.loads(p.stdout)
    except Exception:
        s = p.stdout.find("{")
        if s >= 0:
            try:
                rep = json.loads(p.stdout[s:])
            except Exception:
                rep = None
    return p, rep


def codes_hit(rep, field=None):
    out = set()
    for pr in (rep or {}).get("problems", []):
        if field is None or pr.get("field") == field:
            out.add(pr.get("problem"))
    return out


def with_mutation(mutate):
    d = json.load(open(REG))
    mutate(d)
    fd, path = tempfile.mkstemp(suffix=".json", dir="/tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(d, f)
    return path


def main():
    if not os.path.exists(CANDIDATE):
        print(f"missing {CANDIDATE}")
        return 1

    # ---- real data must validate clean -------------------------------------
    p, rep = run()
    check("real.ok", isinstance(rep, dict) and rep.get("ok") is True,
          str((rep or {}).get("problems"))[:100])
    check("real.exit_zero", p.returncode == 0, f"rc={p.returncode}")
    check("real.no_problems", isinstance(rep, dict) and rep.get("problems") == [],
          str(len((rep or {}).get("problems") or [])))

    # ---- lifecycle ----------------------------------------------------------
    t = with_mutation(lambda d: d["candidates"][0].update(status="ALMOST_QUALIFIED"))
    try:
        p2, rep2 = run(reg=t)
    finally:
        os.unlink(t)
    check("status.unknown_rejected", "status" in codes_hit(rep2, "status") and p2.returncode == 1,
          f"codes={sorted(codes_hit(rep2, 'status'))} rc={p2.returncode}")

    # ---- identity -----------------------------------------------------------
    def dup(d):
        d["candidates"].append(copy.deepcopy(d["candidates"][0]))
    t = with_mutation(dup)
    try:
        p3, rep3 = run(reg=t)
    finally:
        os.unlink(t)
    check("id.duplicate_rejected", "duplicate" in codes_hit(rep3, "id") and p3.returncode == 1,
          f"codes={sorted(codes_hit(rep3, 'id'))}")

    t = with_mutation(lambda d: d["candidates"][0].pop("id"))
    try:
        _, rep4 = run(reg=t)
    finally:
        os.unlink(t)
    check("id.missing_rejected", "missing" in codes_hit(rep4, "id"),
          f"codes={sorted(codes_hit(rep4, 'id'))}")

    # ---- dispatch rule ------------------------------------------------------
    def prod_no_cats(d):
        cand = [c for c in d["candidates"] if c.get("status") == "PRODUCTION"][0]
        cand["approved_task_categories"] = []
    t = with_mutation(prod_no_cats)
    try:
        p5, rep5 = run(reg=t)
    finally:
        os.unlink(t)
    check("dispatch.production_needs_categories",
          "category" in codes_hit(rep5, "approved_task_categories") and p5.returncode == 1,
          f"codes={sorted(codes_hit(rep5, 'approved_task_categories'))}")

    def qual_no_cats(d):
        d["candidates"][1]["status"] = "QUALIFIED"
        d["candidates"][1]["approved_task_categories"] = []
    t = with_mutation(qual_no_cats)
    try:
        _, rep6 = run(reg=t)
    finally:
        os.unlink(t)
    check("dispatch.qualified_needs_categories", "category" in codes_hit(rep6, "approved_task_categories"),
          f"codes={sorted(codes_hit(rep6, 'approved_task_categories'))}")

    # ---- lineage ------------------------------------------------------------
    t = with_mutation(lambda d: d["candidates"][0].update(base_lineage="Qwen/Qwen3-Other"))
    try:
        _, rep7 = run(reg=t)
    finally:
        os.unlink(t)
    check("lineage.mismatch_rejected", "lineage" in codes_hit(rep7, "base_lineage"),
          f"codes={sorted(codes_hit(rep7, 'base_lineage'))}")

    # ---- profiles -----------------------------------------------------------
    pdir = tempfile.mkdtemp(prefix="real04-prof-")
    try:
        good = json.load(open(os.path.join(PROFILES, "rtx5090-dr100-qwen-v2.json")))
        bad_missing = dict(good); bad_missing.pop("api_url")
        bad_type = dict(good); bad_type["schema_version"] = "2"
        bad_succ = dict(good); bad_succ["successor_profile"] = "profiles/does-not-exist.json"
        for nm, obj in (("a.json", bad_missing), ("b.json", bad_type), ("c.json", bad_succ)):
            json.dump(obj, open(os.path.join(pdir, nm), "w"))
        p8, rep8 = run(profiles=pdir)
    finally:
        import shutil
        shutil.rmtree(pdir, ignore_errors=True)
    check("profile.missing_key", "missing" in codes_hit(rep8),
          f"codes={sorted(codes_hit(rep8))}")
    check("profile.wrong_type", "type" in codes_hit(rep8), f"codes={sorted(codes_hit(rep8))}")
    check("profile.dangling_successor", "successor" in codes_hit(rep8),
          f"codes={sorted(codes_hit(rep8))}")
    check("profile.bad_dir_exit_nonzero", p8.returncode == 1, f"rc={p8.returncode}")

    print()
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"{passed}/{EXPECTED_CHECKS} assertions passed")
    return 0 if passed == EXPECTED_CHECKS and len(results) == EXPECTED_CHECKS else 1


if __name__ == "__main__":
    sys.exit(main())
