#!/usr/bin/env python3
"""Hidden acceptance for REAL-03 — Flow42 cache parser hardening.

    WORKER_WS=<dir> python3 test_flow42_parse_hidden.py

Candidate must be <WORKER_WS>/f42_absmap_parse.py and support:

    python3 f42_absmap_parse.py <cache-file> [--json] [--allow-schema-mismatch]

With --json it prints exactly one JSON object:

    {"schema": "7" | null,
     "refused": <bool>,
     "records": <int>,
     "rejects": [{"line": <int>, "reason": "<code>"}],
     "reject_counts": {"<code>": <int>}}

and exits 0 when parsed, 2 when refused, 1 when the file cannot be read.
Reason codes: field_count, numeric, base64, schema.

Fixtures are generated from a real Flow42 cache in the evidence tree, so the parse paths exercised are
the ones production uses.
"""
import glob
import json
import os
import subprocess
import sys
import tempfile

WS = os.environ.get("WORKER_WS", os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.expanduser("~/.hermes/profiles/hermes-supervisor/cache/flow42-evidence/absmap_cache")
CANDIDATE = os.path.join(WS, "f42_absmap_parse.py")
EXPECTED_CHECKS = 12

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(f"{'PASS' if cond else 'FAIL'} {name:52} {detail}")


def pick_cache():
    """The largest real cache: the one with the most records exercises both good and bad lines."""
    best, best_n = None, -1
    for p in glob.glob(os.path.join(CACHE_DIR, "*")):
        try:
            raw = open(p, "rb").read().decode("latin-1")
        except Exception:
            continue
        n = sum(1 for l in raw.split("\n") if l.strip() and not l.startswith("#"))
        if n > best_n:
            best, best_n = p, n
    return best


def run(path, *extra):
    p = subprocess.run([sys.executable, CANDIDATE, path, "--json", *extra],
                       capture_output=True, text=True, timeout=300,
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


def mutate(src_text, field_index, value, only_first=True):
    lines = src_text.split("\n")
    done = 0
    for i, l in enumerate(lines):
        if l.strip() and not l.startswith("#"):
            f = l.split("|")
            if len(f) > field_index:
                f[field_index] = value
                lines[i] = "|".join(f)
                done += 1
                if only_first:
                    break
    return "\n".join(lines), done


def write_tmp(text):
    fd, path = tempfile.mkstemp(suffix=".cache", dir="/tmp")
    with os.fdopen(fd, "wb") as f:
        f.write(text.encode("latin-1"))
    return path


def main():
    if not os.path.exists(CANDIDATE):
        print(f"missing {CANDIDATE}")
        return 1
    src = pick_cache()
    if not src:
        print("no real cache found to build fixtures from")
        return 1
    text = open(src, "rb").read().decode("latin-1")
    body = [l for l in text.split("\n") if l.strip() and not l.startswith("#")]

    # ---- clean corpus -------------------------------------------------------
    p, rep = run(src)
    check("clean.parsed", p.returncode == 0 and isinstance(rep, dict), f"rc={p.returncode}")
    check("clean.record_count", isinstance(rep, dict) and rep.get("records") == 129,
          str((rep or {}).get("records")))
    check("clean.field_count_rejects",
          isinstance(rep, dict) and (rep.get("reject_counts") or {}).get("field_count") == 11,
          str((rep or {}).get("reject_counts")))
    check("clean.schema_echoed", isinstance(rep, dict) and rep.get("schema") == "7",
          str((rep or {}).get("schema")))

    # ---- a bad numeric value must not destroy the file ----------------------
    bad_num, n = mutate(text, 5, "NOT_A_TICK")
    t = write_tmp(bad_num)
    try:
        p2, rep2 = run(t)
    finally:
        os.unlink(t)
    check("numeric.no_crash", p2.returncode == 0, f"rc={p2.returncode}")
    check("numeric.record_survives",
          isinstance(rep2, dict) and (rep2.get("records") or 0) >= 128, str((rep2 or {}).get("records")))
    check("numeric.reason_recorded",
          isinstance(rep2, dict) and (rep2.get("reject_counts") or {}).get("numeric", 0) >= 1,
          str((rep2 or {}).get("reject_counts")))

    # ---- base64 and anchor price ------------------------------------------
    bad_b64, _ = mutate(text, 28, "!!!not-base64!!!")
    t = write_tmp(bad_b64)
    try:
        _, rep3 = run(t)
    finally:
        os.unlink(t)
    check("base64.reason_recorded",
          isinstance(rep3, dict) and (rep3.get("reject_counts") or {}).get("base64", 0) >= 1,
          str((rep3 or {}).get("reject_counts")))

    bad_px, _ = mutate(text, 29, "not-a-price")
    t = write_tmp(bad_px)
    try:
        _, rep4 = run(t)
    finally:
        os.unlink(t)
    check("anchor.numeric_reason",
          isinstance(rep4, dict) and (rep4.get("reject_counts") or {}).get("numeric", 0) >= 1,
          str((rep4 or {}).get("reject_counts")))

    # ---- schema tag is load-bearing ---------------------------------------
    wrong = text.replace("# schema=7", "# schema=6", 1)
    t = write_tmp(wrong)
    try:
        p5, rep5 = run(t)
        p5b, rep5b = run(t, "--allow-schema-mismatch")
    finally:
        os.unlink(t)
    check("schema.mismatch_refused", p5.returncode == 2 and isinstance(rep5, dict)
          and rep5.get("refused") is True, f"rc={p5.returncode}")
    check("schema.mismatch_overridable", p5b.returncode == 0
          and (rep5b or {}).get("refused") is False, f"rc={p5b.returncode}")

    noschema = "\n".join(l for l in text.split("\n") if "schema=" not in l)
    t = write_tmp(noschema)
    try:
        p6, rep6 = run(t)
    finally:
        os.unlink(t)
    check("schema.missing_refused", p6.returncode == 2, f"rc={p6.returncode}")

    print()
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"{passed}/{EXPECTED_CHECKS} assertions passed")
    return 0 if passed == EXPECTED_CHECKS and len(results) == EXPECTED_CHECKS else 1


if __name__ == "__main__":
    sys.exit(main())
