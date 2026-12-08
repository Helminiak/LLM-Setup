#!/usr/bin/env python3
"""FLOW42 normaliser — fold every parsed AbsorptionMap cache into one canonical dataset.

Produces:
  FLOW42_EVENT_SCHEMA.json   - the schema contract, with per-field provenance
  FLOW42_DATA_COVERAGE.csv   - one row per (source file, day) with counts and hashes

Design rules (all load-bearing):
  * Deterministic code only. No model arithmetic anywhere. The fleet candidate is
    deterministically 2.2x wrong on exact counting (ledger Entry 63 a1_exact), so
    nothing numeric in this output may come from a model.
  * Cache identity = instrument + period + SETTINGS HASH. The settings hash
    partitions data: ES/874DD659 and NQ/E09B7926 are different datasets, not
    duplicate views. Never aggregate across hashes without keeping the hash.
  * Provenance is per-record: source path, source sha256, cache settings hash.
  * Distinguish clearly:
      signal_ts  = indicator-recorded marker time (from the cache)
      write_ts   = when the addon persisted the record (NOT market time)
      collected  = when we copied the file (NOT market time)
    `signal_ts` is NOT proven to be "first observable signal appearance". Evidence
    does not establish that; it is the marker timestamp the indicator recorded.
  * Discovery window 2026-11-30..2026-12-02, held-out 2026-12-03..2026-12-04.
    Rows are labelled so held-out outcomes cannot leak into rule development.
"""

# ---- validation (REAL-02 reference) ----------------------------------------
import json as _json
import re as _re
import sys as _sys

_REQUIRED = ["type", "version", "state", "strength", "imbalance", "signal_ts", "origin_ts",
             "confirm_ts", "write_ts", "record_key", "settings_hash", "source_file",
             "source_sha256", "window"]
_ENUMS = {"type": {"ABS"}, "strength": {"Strong", "Weak"},
          "imbalance": {"AskImbalance", "BidImbalance"},
          "window": {"discovery", "heldout", "outside"}}
_TS = _re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(\.\d+)?$")
_SHA = _re.compile(r"^[0-9a-f]{64}$")
_RANGE = _re.compile(r"^(px_[a-g]|vol_[a-d]|n_[a-d]|level_[a-c])$")


def validate_records(path):
    problems = []
    n = 0
    with open(path) as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            n += 1
            try:
                rec = _json.loads(line)
            except Exception:
                problems.append({"line": lineno, "field": "<record>", "problem": "type"})
                continue
            if not isinstance(rec, dict):
                problems.append({"line": lineno, "field": "<record>", "problem": "type"})
                continue
            for name in _REQUIRED:
                if name not in rec:
                    problems.append({"line": lineno, "field": name, "problem": "missing"})
            if "version" in rec and (not isinstance(rec["version"], int) or isinstance(rec["version"], bool)):
                problems.append({"line": lineno, "field": "version", "problem": "type"})
            for name, allowed in _ENUMS.items():
                if name in rec and rec[name] not in allowed:
                    problems.append({"line": lineno, "field": name, "problem": "enum"})
            for name in ("signal_ts", "origin_ts", "confirm_ts", "write_ts"):
                if name in rec and not (isinstance(rec[name], str) and _TS.match(rec[name])):
                    problems.append({"line": lineno, "field": name, "problem": "timestamp"})
            if "source_sha256" in rec and not (isinstance(rec["source_sha256"], str)
                                               and _SHA.match(rec["source_sha256"])):
                problems.append({"line": lineno, "field": "source_sha256", "problem": "sha256"})
            for k, v in rec.items():
                if _RANGE.match(k):
                    try:
                        float(v)
                    except Exception:
                        problems.append({"line": lineno, "field": k, "problem": "range"})
    return {"records": n, "problems": problems, "ok": not problems}


if "--validate" in _sys.argv:
    _i = _sys.argv.index("--validate")
    if _i + 1 >= len(_sys.argv):
        print("usage: flow42_normalize.py --validate <events.jsonl>", file=_sys.stderr)
        _sys.exit(2)
    _rep = validate_records(_sys.argv[_i + 1])
    print(_json.dumps(_rep))
    _sys.exit(0 if _rep["ok"] else 1)


import base64
import csv
import datetime
import glob
import hashlib
import json
import os
import sys

EPOCH_TICKS = 621355968000000000
DISCOVERY = ("2026-11-30", "2026-12-02")
HELDOUT = ("2026-12-03", "2026-12-04")

FIELD_SPEC = [
    ("type", "string", "observed", "record discriminator, always 'ABS'"),
    ("version", "int", "observed", "record schema version, always 1 in sample"),
    ("state", "string", "observed", "marker state, 'Confirmed' in all observed records"),
    ("strength", "string", "observed", "'Strong' | 'Weak'"),
    ("imbalance", "string", "observed", "'AskImbalance' | 'BidImbalance'"),
    ("signal_ts", "iso8601", "observed", "marker timestamp decoded from .NET ticks; NOT proven first-observable"),
    ("origin_ts", "iso8601", "observed", "earlier marker timestamp, typically 1-4 min before signal_ts"),
    ("confirm_ts", "iso8601", "observed", "earlier marker timestamp, typically ~3 min before signal_ts"),
    ("write_ts", "iso8601", "observed", "addon persistence time; NOT market-event time"),
    ("record_key", "string", "observed", "base64 field decoded; reads 'ABS <n>'"),
    ("anchor_price", "float", "observed", "trailing price field"),
    ("px_a..px_g", "string", "unverified", "price-like numerics; semantics not established"),
    ("vol_a..vol_d", "string", "unverified", "volume-like numerics; semantics not established"),
    ("n_a..n_d", "string", "unverified", "count-like numerics; semantics not established"),
    ("level_a..level_c", "string", "unverified", "level-like numerics; semantics not established"),
    ("flag", "string", "unverified", "single numeric flag; semantics not established"),
    ("settings_hash", "string", "observed", "cache settings hash; partitions datasets"),
    ("source_file", "string", "observed", "local evidence path"),
    ("source_sha256", "string", "observed", "sha256 of the local copy"),
    ("window", "string", "derived", "discovery | heldout | outside"),
]


def ticks_to_iso(t):
    try:
        dt = datetime.datetime(1970, 1, 1) + datetime.timedelta(
            microseconds=(int(t) - EPOCH_TICKS) // 10)
        return dt.isoformat(sep=" ")
    except Exception:
        return None


def header_meta(lines):
    meta = {}
    for line in lines:
        body = line.lstrip("#").strip()
        if "=" in body:
            k, v = body.split("=", 1)
            meta[k.strip()] = v.strip()
    return meta


def window_of(day):
    if DISCOVERY[0] <= day <= DISCOVERY[1]:
        return "discovery"
    if HELDOUT[0] <= day <= HELDOUT[1]:
        return "heldout"
    return "outside"


def parse_file(path):
    sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
    raw = open(path, "rb").read().decode("latin-1")
    hdr, recs, rejects = [], [], 0
    for line in raw.split("\n"):
        line = line.rstrip("\r")
        if not line.strip():
            continue
        if line.startswith("#"):
            hdr.append(line)
            continue
        f = line.split("|")
        if len(f) != 30 or f[0] != "ABS":
            rejects += 1
            continue
        meta = header_meta(hdr)
        sig = ticks_to_iso(f[5])
        rec = {
            "type": f[0], "version": int(f[1]), "state": f[2], "strength": f[3],
            "imbalance": f[4], "signal_ts": sig,
            "origin_ts": ticks_to_iso(f[6]), "confirm_ts": ticks_to_iso(f[7]),
            "write_ts": ticks_to_iso(f[27]),
            "record_key": base64.b64decode(f[28]).decode("ascii", "replace"),
            "anchor_price": float(f[29]),
            "settings_hash": meta.get("settingsHash", "?"),
            "source_file": path, "source_sha256": sha,
            "window": window_of((sig or "")[:10]),
        }
        for i, name in ((8, "px_a"), (9, "px_b"), (10, "px_c"), (11, "px_d"),
                        (12, "vol_a"), (13, "vol_b"), (14, "vol_c"), (15, "vol_d"),
                        (16, "px_e"), (17, "px_f"), (18, "px_g"),
                        (19, "n_a"), (20, "n_b"), (21, "n_c"), (22, "n_d"),
                        (23, "level_a"), (24, "level_b"), (25, "level_c"), (26, "flag")):
            rec[name] = f[i]
        recs.append(rec)
    return hdr, meta if recs else header_meta(hdr), recs, rejects, sha


def main(evidence_dir, outdir):
    os.makedirs(outdir, exist_ok=True)
    paths = sorted(glob.glob(os.path.join(evidence_dir, "absmap_cache", "*")))
    allrecs, cover = [], []
    for p in paths:
        if not os.path.isfile(p):
            continue
        hdr, meta, recs, rejects, sha = parse_file(p)
        allrecs.extend(recs)
        cover.append({
            "source_file": os.path.basename(p),
            "settings_hash": meta.get("settingsHash", "?"),
            "schema": meta.get("schema", "?"),
            "bytes": os.path.getsize(p),
            "records": len(recs),
            "rejects": rejects,
            "sha256": sha[:16],
            "instruments_days": ";".join(sorted({r["signal_ts"][:10] for r in recs})) or "-",
        })

    # -- deduplicate -------------------------------------------------------
    # Each cache file is REWRITTEN during playback, so the evidence dir holds several
    # snapshots of the same records. Counting raw rows would inflate every number.
    # Identity = (settings_hash, record_key, signal_ts). Provenance keeps every
    # source that observed the record, and we report both seen and unique counts.
    uniq = {}
    for r in allrecs:
        k = (r["settings_hash"], r["record_key"], r["signal_ts"])
        if k in uniq:
            uniq[k]["seen_in"].append(os.path.basename(r["source_file"]))
            uniq[k]["duplicates"] += 1
        else:
            r["seen_in"] = [os.path.basename(r["source_file"])]
            r["duplicates"] = 0
            uniq[k] = r
    deduped = sorted(uniq.values(), key=lambda x: (x["signal_ts"] or "", x["record_key"]))
    seen_total = len(allrecs)
    allrecs = deduped

    # coverage grouped by settings hash + window + day, on deduplicated records
    byhash = {}
    for r in allrecs:
        k = (r["settings_hash"], r["window"], r["signal_ts"][:10])
        byhash[k] = byhash.get(k, 0) + 1

    cov_path = os.path.join(outdir, "FLOW42_DATA_COVERAGE.csv")
    with open(cov_path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["source_file", "settings_hash", "schema", "bytes",
                    "records", "rejects", "sha256_16", "days_present"])
        for c in cover:
            w.writerow([c["source_file"], c["settings_hash"], c["schema"], c["bytes"],
                        c["records"], c["rejects"], c["sha256"], c["instruments_days"]])
        w.writerow([])
        w.writerow(["# settings_hash", "window", "day", "signals"])
        for (h, win, day), n in sorted(byhash.items()):
            w.writerow([h, win, day, n])

    schema_path = os.path.join(outdir, "FLOW42_EVENT_SCHEMA.json")
    json.dump({
        "schema_name": "flow42.absorption_marker",
        "schema_version": 1,
        "source_format": {"cache": "AbsorptionMapCache", "encoding": "latin-1 text",
                          "delimiter": "|", "fields": 30, "header_schema_tag": 7},
        "fields": [{"name": n, "type": t, "provenance": p, "note": d}
                   for n, t, p, d in FIELD_SPEC],
        "timestamp_semantics": {
            "signal_ts": "indicator-recorded marker time; NOT proven first-observable",
            "write_ts": "addon persistence time; NOT market-event time",
            "collected": "local copy time; NOT market time",
            "timebase": ".NET ticks = 100ns since 0001-01-01, converted to naive local ISO",
            "uncertainty": "timezone offset not independently verified; treat as wall-clock",
        },
        "partitioning": "records are partitioned by (settings_hash, instrument, period); "
                        "never aggregate across settings_hash without preserving it",
        "windows": {"discovery": DISCOVERY, "heldout": HELDOUT,
                    "rule": "heldout rows must not inform candidate-rule development"},
        "deterministic_verification": "all counts/derived stats produced by code, never a model "
                                      "(candidate is deterministically 2.2x wrong on exact counting)",
    }, open(schema_path, "w"), indent=1)

    events_path = os.path.join(outdir, "FLOW42_EVENTS.jsonl")
    with open(events_path, "w") as fh:
        for r in sorted(allrecs, key=lambda x: (x["signal_ts"] or "", x["source_sha256"])):
            fh.write(json.dumps(r) + "\n")

    print(f"files scanned : {len(cover)}")
    print(f"records seen  : {seen_total}")
    print(f"records unique: {len(allrecs)}")
    print(f"duplicates    : {seen_total - len(allrecs)}")
    print(f"coverage csv  : {cov_path}")
    print(f"schema json   : {schema_path}")
    print(f"events jsonl  : {events_path}")
    print("\nsignals by (settings_hash, window):")
    agg = {}
    for r in allrecs:
        k = (r["settings_hash"], r["window"])
        agg[k] = agg.get(k, 0) + 1
    for k in sorted(agg):
        print(f"  {k[0]:10s} {k[1]:10s} {agg[k]}")
    print("\nsignals by (settings_hash, day):")
    for (h, win, day), n in sorted(byhash.items()):
        print(f"  {h:10s} {day}  {win:9s} {n}")


if __name__ == "__main__":
    ev = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser(
        "~/.hermes/profiles/hermes-supervisor/cache/flow42-evidence")
    od = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
    main(ev, od)
