#!/usr/bin/env python3
"""Build the machine-readable rows of the canonical LLM engineering testing book.

Reads one campaign evidence directory (the ``experiments/*.json`` arm records written by
``tools/campaign``) and emits ``registry/testing-book.jsonl``: one JSON object per arm run.

Design rules:
  * Read-only over evidence. Never invents a value: a field the evidence does not carry is
    emitted as null with the reason recorded in ``unrecorded``.
  * Reasoning tokens are recorded together with their provenance, because the campaign
    records carry both a measured count and an estimate and the two must never be conflated.
  * Idempotent: same inputs -> byte-identical output, sorted by (started, arm).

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

STATUS_BY_SOURCE = {
    # A run on the frozen engineering suite at n>=4 is a measurement, not a qualification.
    "measurement": "TESTED",
}


def _sha_prefix(value):
    if not value:
        return None
    return str(value)[:16]


def _row(record_path: str) -> dict:
    with open(record_path, "r", encoding="utf-8") as handle:
        record = json.load(handle)
    spec = record.get("spec") or {}
    summary = record.get("summary") or {}
    adapter = spec.get("adapter") or {}

    rows = record.get("rows") or []
    per_task: dict[str, dict[str, int]] = {}
    reasoning_nonnull = 0
    for item in rows:
        task = item.get("id")
        slot = per_task.setdefault(task, {"accepted": 0, "attempts": 0})
        slot["attempts"] += 1
        if item.get("accepted"):
            slot["accepted"] += 1
        if item.get("reasoning_tokens") is not None:
            reasoning_nonnull += 1

    if summary.get("reasoning_tokens") is not None and reasoning_nonnull == len(rows) and rows:
        reasoning_source = "measured"
    elif summary.get("reasoning_tokens") is not None:
        reasoning_source = "mixed: measured where the server reported it, estimated otherwise"
    elif rows:
        reasoning_source = "estimated"
    else:
        reasoning_source = None

    unrecorded = []
    for field, meaning in (
        ("prefill_tps_task_weighted", "no task-level prefill aggregate in the arm record"),
        ("end_to_end_task_minutes", "no per-task wall clock beyond median_wall_ms"),
        ("reviewer_findings", "review verdicts live in results/*/reports, not in the arm record"),
        ("corrective_attempts", "acceptance is first-pass only; corrections are recorded per task elsewhere"),
        ("cpu_gpu_ram_swap_detail", "resource samples live in experiments/resource-samples.jsonl"),
        ("dfash2_settings", "not used by these arms"),
    ):
        unrecorded.append({"field": field, "reason": meaning})

    return {
        "experiment_id": spec.get("id"),
        "started": record.get("started"),
        "record": os.path.basename(record_path),
        "record_sha256": hashlib.sha256(open(record_path, "rb").read()).hexdigest()[:16],
        "candidate": adapter.get("path") or spec.get("model"),
        "adapter_scale": adapter.get("scale"),
        "variable": spec.get("variable"),
        "control": spec.get("control"),
        "model_sha256_prefix": _sha_prefix((spec.get("artifacts") or {}).get("model")),
        "engram_sha256_prefix": _sha_prefix((spec.get("artifacts") or {}).get("ple")),
        "mmproj_sha256_prefix": _sha_prefix((spec.get("artifacts") or {}).get("mmproj")),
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
        "accepted": summary.get("accepted"),
        "attempted_acceptance": summary.get("attempted_acceptance"),
        "first_pass_rate": summary.get("first_pass_rate"),
        "accepted_per_hour": summary.get("accepted_per_hour"),
        "completion_tokens": summary.get("completion_tokens"),
        "reasoning_tokens": summary.get("reasoning_tokens"),
        "reasoning_tokens_source": reasoning_source,
        "reasoning_per_accepted": summary.get("reasoning_per_accepted"),
        "tokens_per_accepted": summary.get("tokens_per_accepted"),
        "median_wall_ms": summary.get("median_wall_ms"),
        "truncations": summary.get("truncations"),
        "per_task": dict(sorted(per_task.items())),
        "status": STATUS_BY_SOURCE["measurement"],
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
        print(f"no arm records under {args.experiments}", file=sys.stderr)
        return 2

    rows = [_row(os.path.join(args.experiments, name)) for name in names]
    rows.sort(key=lambda row: (row.get("started") or "", row.get("experiment_id") or ""))

    with open(args.out, "w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
    print(f"wrote {len(rows)} rows to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
