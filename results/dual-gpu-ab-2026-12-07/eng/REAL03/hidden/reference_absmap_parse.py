#!/usr/bin/env python3
"""Flow42 AbsorptionMap cache parser — reference implementation for REAL-03 acceptance.

Behaviour differences from the version in the repository, all of them defect fixes:

  * one malformed record no longer destroys the file: conversion failures become typed rejects
    (field_count / numeric / base64) instead of raising out of parse()
  * the header schema tag is load-bearing: schema != 7 refuses the file (exit 2) unless
    --allow-schema-mismatch is given, because a different schema means a different field map
  * --json emits one object for machine consumption, and the CLI exit code distinguishes
    parsed (0), refused (2) and unreadable (1)

Everything numeric is still produced by code, never by a model.
"""
import argparse
import base64
import datetime
import json
import re
import sys

EPOCH_TICKS = 621355968000000000
EXPECTED_SCHEMA = "7"

RAW_FIELDS = {
    8: "px_a", 9: "px_b", 10: "px_c", 11: "px_d",
    12: "vol_a", 13: "vol_b", 14: "vol_c", 15: "vol_d",
    16: "px_e", 17: "px_f", 18: "px_g",
    19: "n_a", 20: "n_b", 21: "n_c", 22: "n_d",
    23: "level_a", 24: "level_b", 25: "level_c",
    26: "flag",
}


def ticks_to_dt(t):
    return datetime.datetime(1970, 1, 1) + datetime.timedelta(
        microseconds=(int(t) - EPOCH_TICKS) // 10
    )


def read_schema(header):
    for h in header:
        m = re.search(r"schema\s*=\s*(\S+)", h)
        if m:
            return m.group(1).strip()
    return None


def parse(path, allow_schema_mismatch=False):
    """Return a result dict. Never raises for malformed content."""
    raw = open(path, "rb").read().decode("latin-1")
    header, records, rejects = [], [], []
    for lineno, line in enumerate(raw.split("\n"), 1):
        line = line.rstrip("\r")
        if not line.strip():
            continue
        if line.startswith("#"):
            header.append(line.strip())
            continue
        f = line.split("|")
        if len(f) != 30:
            rejects.append({"line": lineno, "reason": "field_count"})
            continue
        if f[0] != "ABS":
            rejects.append({"line": lineno, "reason": "field_count"})
            continue
        try:
            rec = {
                "type": f[0],
                "version": int(f[1]),
                "state": f[2],
                "strength": f[3],
                "imbalance": f[4],
                "signal_ts": ticks_to_dt(f[5]).isoformat(sep=" "),
                "origin_ts": ticks_to_dt(f[6]).isoformat(sep=" "),
                "confirm_ts": ticks_to_dt(f[7]).isoformat(sep=" "),
                "write_ts": ticks_to_dt(f[27]).isoformat(sep=" "),
            }
        except (ValueError, TypeError, OverflowError):
            rejects.append({"line": lineno, "reason": "numeric"})
            continue
        try:
            rec["key"] = base64.b64decode(f[28], validate=True).decode("ascii")
        except Exception:
            rejects.append({"line": lineno, "reason": "base64"})
            continue
        try:
            rec["anchor_price"] = float(f[29])
        except (ValueError, TypeError):
            rejects.append({"line": lineno, "reason": "numeric"})
            continue
        for i, name in RAW_FIELDS.items():
            rec[name] = f[i]
        records.append(rec)

    schema = read_schema(header)
    refused = schema != EXPECTED_SCHEMA and not allow_schema_mismatch
    if refused:
        rejects.append({"line": 0, "reason": "schema"})
    counts = {}
    for r in rejects:
        counts[r["reason"]] = counts.get(r["reason"], 0) + 1
    return {"schema": schema, "refused": refused, "records": len(records),
            "rejects": rejects, "reject_counts": counts, "header": header}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default="ES_DEC26_Minute_1_v2_874DD659.cache")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--allow-schema-mismatch", action="store_true")
    a = ap.parse_args(argv)
    try:
        res = parse(a.path, a.allow_schema_mismatch)
    except OSError as e:
        print(f"cannot read {a.path}: {e}", file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps({k: res[k] for k in
                          ("schema", "refused", "records", "rejects", "reject_counts")}))
    else:
        print(f"file: {a.path}")
        for h in res["header"]:
            print("  " + h)
        print(f"schema: {res['schema']}  records: {res['records']}  rejects: {len(res['rejects'])}")
        for code, n in sorted(res["reject_counts"].items()):
            print(f"  {code}: {n}")
    if res["refused"]:
        print(f"REFUSED: schema {res['schema']!r} is not {EXPECTED_SCHEMA!r}; "
              f"the field map is only valid for schema {EXPECTED_SCHEMA}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
