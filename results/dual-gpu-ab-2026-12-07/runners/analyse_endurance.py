#!/usr/bin/env python3
"""Analyse an endurance run's JSONL journal into the numbers the qualification gates need.

Usage:
    python3 analyse_endurance.py [--json <journal>] --manifest <manifest>

Behaviour (the contract the qualification gate consumes):

* The canonical journal is /home/joe/.local/state/qwenguard/endurance_final.jsonl.
  endurance2.jsonl holds aborted / superseded runs and is NEVER the default. An
  explicit --json PATH overrides the default, and "source" echoes what was actually read.
* Only records with "kind": "req" contribute to statistics; "telemetry", "identity"
  and anything else are ignored.
* Coverage is measured against the *declared* window from the manifest, not the span
  the journal happens to cover: coverage = (last - first request ts) / window length.
* Nothing is pooled: every lane is reported on its own, and every workload inside a
  lane is reported on its own.
* Failed requests are counted in "failures" but their wall_ms is not latency evidence,
  so they never enter the p50.
* p50 is nearest rank: with n sorted values take index ceil(0.5 * n) - 1
  (n=4 -> 2nd smallest, n=2 -> smallest).

Exactly one JSON object is printed on stdout. A manifest that cannot be read or
parsed exits non-zero with a message on stderr.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys

CANONICAL_JOURNAL = "/home/joe/.local/state/qwenguard/endurance_final.jsonl"
P50_METHOD = "nearest_rank"


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def fail(msg: str) -> "NoReturn":  # noqa: F821 - documented, never returns
    print(f"analyse_endurance: {msg}", file=sys.stderr)
    raise SystemExit(1)


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def parse_bound(value) -> float:
    """Manifest bounds are ISO-8601 strings; tolerate epoch numbers too."""
    if isinstance(value, bool):
        raise ValueError(f"bound must be a number or ISO-8601 string, got boolean")
    if _is_number(value):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        for candidate in (text, text.replace("Z", "+00:00")):  # 'Z' unsupported pre-3.11
            try:
                return dt.datetime.fromisoformat(candidate).timestamp()
            except ValueError:
                continue
        raise ValueError(f"bound is not a valid ISO-8601 timestamp: {value!r}")
    raise ValueError(f"bound must be a number or ISO-8601 string, got {type(value).__name__}")


def nearest_rank_p50(values):
    """p50 by nearest rank: ceil(0.5 * n) - 1 on the sorted values."""
    if not values:
        return None
    ordered = sorted(values)
    idx = math.ceil(0.5 * len(ordered)) - 1
    idx = max(0, min(idx, len(ordered) - 1))
    return ordered[idx]


# --------------------------------------------------------------------------- #
# inputs
# --------------------------------------------------------------------------- #
def load_window_seconds(path: str) -> float:
    """Return the declared window length in seconds. Never returns on a bad manifest."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            manifest = json.load(fh)
    except FileNotFoundError:
        fail(f"manifest not found: {path}")
    except PermissionError:
        fail(f"manifest not readable: {path}")
    except OSError as exc:
        fail(f"cannot read manifest {path}: {exc}")
    except ValueError as exc:  # json.JSONDecodeError is a ValueError
        fail(f"manifest {path} is not valid JSON: {exc}")

    if not isinstance(manifest, dict):
        fail(f"manifest {path} is not a JSON object")
    if "declared_window" not in manifest:
        fail(f"manifest {path} has no 'declared_window' key")

    window = manifest["declared_window"]
    if not isinstance(window, dict):
        fail(f"manifest {path}: 'declared_window' is not an object")
    for key in ("start", "end"):
        if key not in window:
            fail(f"manifest {path}: 'declared_window' is missing '{key}'")
    try:
        start = parse_bound(window["start"])
        end = parse_bound(window["end"])
    except ValueError as exc:
        fail(f"manifest {path}: {exc}")

    duration = end - start
    if duration <= 0:
        # Degenerate manifest window: report 0 coverage rather than divide by zero.
        return 0.0
    return duration


def read_journal(path: str):
    """Read the JSONL journal, keeping only well-formed 'req' records."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
    except FileNotFoundError:
        fail(f"journal not found: {path}")
    except PermissionError:
        fail(f"journal not readable: {path}")
    except OSError as exc:
        fail(f"cannot read journal {path}: {exc}")

    reqs = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue  # unparseable line: not a request, ignore
        if not isinstance(rec, dict) or rec.get("kind") != "req":
            continue  # telemetry / identity / unknown kinds are not requests
        if not _is_number(rec.get("ts")):
            continue  # cannot place in the window: ignore
        reqs.append(rec)
    return reqs


# --------------------------------------------------------------------------- #
# analysis
# --------------------------------------------------------------------------- #
def coverage_fraction(reqs, window_seconds: float) -> float:
    """Span of the *observed requests* divided by the *declared window* length."""
    if not reqs or window_seconds <= 0:
        return 0.0
    timestamps = [r["ts"] for r in reqs]
    return (max(timestamps) - min(timestamps)) / window_seconds


def build_report(journal_path: str, reqs, coverage: float) -> dict:
    """Per lane, per workload -- never pooled."""
    lanes: dict = {}
    for rec in reqs:
        lane, workload = rec.get("lane"), rec.get("workload")
        if lane is None or workload is None:
            continue
        cell = lanes.setdefault(str(lane), {}).setdefault(
            str(workload), {"wall_ms": [], "failures": 0}
        )
        if rec.get("ok"):
            if _is_number(rec.get("wall_ms")):
                cell["wall_ms"].append(rec["wall_ms"])
        else:
            cell["failures"] += 1

    return {
        "source": journal_path,
        "window": {"coverage_fraction": coverage},
        "lanes": {
            lane: {
                workload: {
                    "p50_wall_ms": nearest_rank_p50(cell["wall_ms"]),
                    "failures": cell["failures"],
                }
                for workload, cell in sorted(cells.items())
            }
            for lane, cells in sorted(lanes.items())
        },
        "p50_method": P50_METHOD,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Analyse an endurance JSONL journal against a declared manifest window."
    )
    parser.add_argument(
        "--json",
        dest="journal",
        default=CANONICAL_JOURNAL,
        help=f"journal to analyse (default: {CANONICAL_JOURNAL})",
    )
    parser.add_argument(
        "--manifest",
        required=True,
        help="manifest whose 'declared_window' defines the qualification window",
    )
    args = parser.parse_args(argv)

    window_seconds = load_window_seconds(args.manifest)
    reqs = read_journal(args.journal)

    report = build_report(args.journal, reqs, coverage_fraction(reqs, window_seconds))
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
