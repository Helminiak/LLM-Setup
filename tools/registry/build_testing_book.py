#!/usr/bin/env python3
"""Build the machine-readable rows of the canonical LLM engineering testing book.

Reads one campaign evidence directory (the ``experiments/*.json`` arm records written by
``tools/campaign``) and emits ``registry/testing-book.jsonl``: one JSON object per arm run.

Design rules:
  * Read-only over evidence. Never invents a value: a field the evidence does not carry is
    emitted as null with the reason recorded in ``unrecorded``.
  * Reasoning tokens are recorded with their provenance. The arm records carry a per-row
    measured count (``reasoning_tokens``, server reported) and a per-row estimate derived from
    character counts (``reasoning_tokens_est``). Where the server reported nothing, the summary
    total is a sum of estimates and must be labelled ``estimated``, never ``measured``.
  * Disposition is carried from reviewed evidence, not inferred from the presence of a file.
    A withdrawn or superseded run must not look usable.
  * Idempotent: same inputs -> byte-identical output, sorted by (started, experiment_id).

Usage:
    python3 tools/registry/build_testing_book.py \
        --experiments results/dual-gpu-ab-2026-12-07/experiments \
        --out registry/testing-book.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

# Reviewed dispositions. Anything not listed here is a plain measurement of the frozen suite
# and is marked TESTED. Every exception names the evidence that decided it.
KNOWN = {
    "exp-00-baseline-20261207T205426.json": {
        "disposition": "SUPERSEDED",
        "caveats": [
            "withdrawn: both arms of this pair graded into a shared <campaign>/<task-id> directory, "
            "so one arm could overwrite the other's model_output.txt between write and check "
            "(reports/CLEAN_N24_BASE_vs_PIV3_20261207.md, 'Retraction first')",
            "its 24 rows are identical in output hash, completion tokens and verdict to "
            "exp-00-baseline-20261207T211118.json, so the pair is one sample, not two",
        ],
    },
    "exp-00-baseline-20261207T211118.json": {
        "disposition": "TESTED",
        "caveats": [
            "duplicate_of: exp-00-baseline-20261207T205426.json (24/24 identical outputs, token "
            "counts and verdicts; timing fields differ) - treat as a single draw, not a repeat",
        ],
    },
}

DEFAULT_CAVEATS = [
    "repeats_declared is stale: the spec records the declared repeat count, not the expanded "
    "request count used here",
]


def sha256_prefix(path: str) -> str:
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()[:16]


def make_row(record_path: str) -> dict:
    with open(record_path, "r", encoding="utf-8") as handle:
        record = json.load(handle)
    if not isinstance(record, dict):
        raise ValueError("%s: top level is not an object" % record_path)

    spec = record.get("spec") or {}
    summary = record.get("summary") or {}
    rows = record.get("rows")
    if not isinstance(spec, dict) or not isinstance(summary, dict):
        raise ValueError("%s: spec/summary is not an object" % record_path)
    if not isinstance(rows, list) or not rows:
        raise ValueError(
            "%s: no row-level results; refusing to emit a summary-only row" % record_path
        )

    adapter = spec.get("adapter") or {}

    per_task: dict[str, dict[str, int]] = {}
    measured_rows = 0
    estimate_rows = 0
    estimate_sum = 0
    for index, item in enumerate(rows):
        if not isinstance(item, dict):
            raise ValueError("%s: row %d is not an object" % (record_path, index))
        accepted = item.get("accepted")
        if not isinstance(accepted, bool):
            raise ValueError(
                "%s: row %d accepted=%r is not a boolean" % (record_path, index, accepted)
            )
        task = item.get("id")
        slot = per_task.setdefault(task, {"accepted": 0, "attempts": 0})
        slot["attempts"] += 1
        slot["accepted"] += int(accepted)
        if item.get("reasoning_tokens") is not None:
            measured_rows += 1
        else:
            est = item.get("reasoning_tokens_est")
            if isinstance(est, int):
                estimate_rows += 1
                estimate_sum += est

    summary_accepted = summary.get("accepted")
    if not isinstance(summary_accepted, int) or isinstance(summary_accepted, bool):
        raise ValueError(
            "%s: summary.accepted=%r is not an integer; refusing to publish an unverifiable total"
            % (record_path, summary_accepted)
        )
    row_accepted = sum(slot["accepted"] for slot in per_task.values())
    if summary_accepted != row_accepted:
        raise ValueError(
            "%s: summary accepted=%d disagrees with row total=%d; refusing to publish a row "
            "that contradicts its own evidence"
            % (record_path, summary_accepted, row_accepted)
        )

    if measured_rows == len(rows):
        reasoning_source = "measured"
        reasoning_tokens = summary.get("reasoning_tokens")
    elif estimate_rows:
        reasoning_source = (
            "estimated"
            if measured_rows == 0
            else "mixed: measured where the server reported it, estimated otherwise"
        )
        reasoning_tokens = summary.get("reasoning_tokens")
    else:
        reasoning_source = "unavailable: no measured count and no estimate in the arm record"
        # A summary of 0 with no underlying per-row value is not a measurement of zero.
        reasoning_tokens = None
    estimate_complete = bool(estimate_rows) and (measured_rows + estimate_rows) == len(rows)

    name = os.path.basename(record_path)
    known = KNOWN.get(name, {})
    unrecorded = [
        {"field": "prefill_tps_task_weighted",
         "reason": "no task-level prefill aggregate in the arm record"},
        {"field": "reviewer_findings",
         "reason": "review verdicts live in results/*/reports, not in the arm record"},
        {"field": "corrective_attempts",
         "reason": "acceptance is first-pass only; corrections are recorded per task elsewhere"},
        {"field": "cpu_gpu_ram_swap_detail",
         "reason": "resource samples live in experiments/resource-samples.jsonl"},
        {"field": "dflash2_settings", "reason": "not used by these arms"},
    ]

    return {
        "experiment_id": spec.get("id"),
        "started": record.get("started"),
        "record": name,
        "record_sha256": sha256_prefix(record_path),
        "candidate": adapter.get("path") or spec.get("model"),
        "adapter_scale": adapter.get("scale"),
        "variable": spec.get("variable"),
        "control": spec.get("control"),
        "model_sha256_prefix": (spec.get("artifacts") or {}).get("model"),
        "engram_sha256_prefix": (spec.get("artifacts") or {}).get("ple"),
        "mmproj_sha256_prefix": (spec.get("artifacts") or {}).get("mmproj"),
        "engine_binary": spec.get("binary"),
        "engine_commit_claimed": "72a780e6a6b5e64aee96379f67765760003d7948",
        "host": "5090FE (dual RTX 5090 32,607 MiB)",
        "gpu": spec.get("gpu"),
        "port": spec.get("port"),
        "mode": spec.get("mode"),
        "alias": spec.get("alias"),
        "ctx": spec.get("ctx"),
        "cache_type_k": spec.get("cache_k"),
        "cache_type_v": spec.get("cache_v"),
        "batch": spec.get("batch"),
        "ubatch": spec.get("ubatch"),
        "spec_draft_n_max": spec.get("spec_draft_n_max"),
        "reasoning_effort": spec.get("reasoning_effort"),
        "sampling": spec.get("sampling"),
        "suite": os.path.basename(spec.get("suite") or "") or None,
        "repeats_declared": record.get("repeats"),
        "requests": summary.get("requests"),
        "accepted": summary_accepted,
        "attempted_acceptance": summary.get("attempted_acceptance"),
        "first_pass_rate": summary.get("first_pass_rate"),
        "accepted_per_hour": summary.get("accepted_per_hour"),
        "completion_tokens": summary.get("completion_tokens"),
        "reasoning_tokens": reasoning_tokens,
        "reasoning_tokens_est_sum": estimate_sum or None,
        "reasoning_tokens_complete": estimate_complete,
        "reasoning_tokens_source": reasoning_source,
        "reasoning_per_accepted": summary.get("reasoning_per_accepted"),
        "tokens_per_accepted": summary.get("tokens_per_accepted"),
        "median_wall_ms": summary.get("median_wall_ms"),
        "truncations": summary.get("truncations"),
        "per_task": dict(sorted(per_task.items())),
        "disposition": known.get("disposition", "TESTED"),
        # qualifying=False marks evidence that cannot carry a promotion decision on its own:
        # a partial repeat set, a single-task probe, or a record with no review behind it.
        # Qualifying means "can rank a candidate": the frozen six-task suite at four repeats
        # (24 requests), no reviewed caveat, and summary coverage equal to the row set.
        "qualifying": bool(
            not known.get("caveats")
            and isinstance(summary.get("attempted_acceptance"), int)
            and summary["attempted_acceptance"] == len(rows)
            and len(rows) == 24
            and len(per_task) == 6
            and all(slot["attempts"] == 4 for slot in per_task.values())
        ),
        "caveats": known.get("caveats", []) + DEFAULT_CAVEATS,
        "deployed": False,
        "unrecorded": unrecorded,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--experiments", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    names = sorted(
        name for name in os.listdir(args.experiments)
        if name.startswith("exp-") and name.endswith(".json")
    )
    if not names:
        print("no arm records under %s" % args.experiments, file=sys.stderr)
        return 2

    rows = [make_row(os.path.join(args.experiments, name)) for name in names]
    rows.sort(key=lambda row: (row.get("started") or "", row.get("experiment_id") or ""))

    with open(args.out, "w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
    print("wrote %d rows to %s" % (len(rows), args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())