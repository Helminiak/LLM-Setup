#!/usr/bin/env python3
"""Generate the Qwen4 LoRA intelligence registry and its coverage record from one observation.

The Hugging Face filter listing is the single listing observation. Both
`registry/qwen4-lora-intelligence.jsonl` and
`registry/qwen4-lora-intelligence-coverage.json` are emitted from it in one run;
`inventory_blob_sha` is computed from the emitted JSONL bytes (git blob hash), never typed.

Existing registry rows are preserved in order. Missing listing ids are appended in sorted
order at listing-only screening depth. Historical rows absent from the current listing are
retained; API checks record gated/private rows (HTTP 401) rather than treating absence as
removal.

Usage:
  python3 scripts/qwen4_lora_registry.py
  python3 scripts/qwen4_lora_registry.py --listing observation.json --observed-at 2026-12-16T04:08:00Z
"""

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "registry" / "qwen4-lora-intelligence.jsonl"
COVERAGE = ROOT / "registry" / "qwen4-lora-intelligence-coverage.json"
LISTING_URL = (
    "https://huggingface.co/api/models"
    "?filter=base_model:adapter:Qwen/Qwen4-35B-A3B&limit=1000"
)
UA = {"User-Agent": "LLM-Setup-qwen4-lora-registry/1.0"}


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git_blob_sha(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def fetch_listing():
    req = urllib.request.Request(LISTING_URL, headers=UA)
    observed_at = utc_now()
    with urllib.request.urlopen(req, timeout=30) as resp:
        status = resp.status
        link = resp.headers.get("Link")
        body = resp.read()
    models = json.loads(body)
    if not isinstance(models, list):
        raise SystemExit("unexpected listing response type")
    pages = 1
    next_link = None
    if link and 'rel="next"' in link:
        next_link = link
        raise SystemExit("pagination is not supported; expected complete filter listing")
    return {
        "request": LISTING_URL,
        "observed_at": observed_at,
        "http_status": status,
        "pages": pages,
        "next_link": next_link,
        "models": models,
        "availability_checks": {},
    }


def load_observation(path, observed_at_override):
    if not path:
        return fetch_listing()
    raw = json.load(open(path))
    if isinstance(raw, list):
        raw = {
            "request": LISTING_URL,
            "observed_at": observed_at_override or utc_now(),
            "http_status": 200,
            "pages": 1,
            "next_link": None,
            "models": raw,
            "availability_checks": {},
        }
    if observed_at_override:
        raw["observed_at"] = observed_at_override
    return raw


def check_availability(repo_id, checked_at):
    url = "https://huggingface.co/api/models/" + repo_id
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            status = resp.status
            data = json.loads(resp.read())
            tags = [t for t in data.get("tags", []) if t.startswith("base_model")]
            return {"http_status": status, "checked_at": checked_at, "base_model_tags": tags}
    except urllib.error.HTTPError as exc:
        return {"http_status": exc.code, "checked_at": checked_at, "base_model_tags": None}


def new_row(repo_id, date):
    return {
        "repo_id": repo_id,
        "revision_sha": None,
        "source_url": "https://huggingface.co/" + repo_id,
        "first_seen": date,
        "last_screened": date,
        "base_lineage": "Qwen/Qwen4-35B-A3B (filter listing; exact revision unverified)",
        "adapter_type": "unverified listing",
        "rank": None,
        "alpha": None,
        "target_modules": None,
        "formats": None,
        "artifact": None,
        "bytes": None,
        "sha256": None,
        "dataset": None,
        "license": None,
        "benchmarks": None,
        "compatibility": None,
        "hardware_estimate": None,
        "conversion_feasibility": None,
        "risks": None,
        "status": "NEEDS_METADATA",
        "next": "Inspect metadata when available",
        "score_total": 10,
        "score_components": {
            "relevance": 8,
            "evidence": 2,
            "integration": 0,
            "efficiency": 0,
            "provenance": 0,
        },
        "screening_depth": "listing_only",
        "local_qualification": "not established",
        "listing_seen": date,
    }


def snapshot_of(cov):
    keep = (
        "date",
        "observed_at",
        "baseline",
        "coverage",
        "inventory_blob_sha",
        "method",
    )
    return {k: cov[k] for k in keep if k in cov}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--listing", help="saved listing observation JSON (default: fetch live)")
    ap.add_argument("--observed-at", help="override observed_at for a saved listing")
    ap.add_argument("--save-observation", help="write the one observation JSON to this path")
    ap.add_argument("--dry-run", action="store_true", help="report only; do not write files")
    args = ap.parse_args()

    obs = load_observation(args.listing, args.observed_at)
    observed_at = obs["observed_at"]
    date = datetime.strptime(observed_at, "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=timezone.utc
    ).astimezone(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")

    models = obs["models"]
    listing_ids = [m["id"] if isinstance(m, dict) else m for m in models]
    if len(listing_ids) != len(set(listing_ids)):
        raise SystemExit("listing contains duplicate ids")
    listing_set = set(listing_ids)

    rows = [json.loads(line) for line in REGISTRY.read_text().splitlines() if line.strip()]
    existing_ids = [r["repo_id"] for r in rows]
    if len(existing_ids) != len(set(existing_ids)):
        raise SystemExit("registry contains duplicate repo_id values")
    existing_set = set(existing_ids)

    # Availability checks for historical rows absent from the listing.
    available = obs.get("availability_checks", {})
    absent_ids = [rid for rid in existing_ids if rid not in listing_set]
    for rid in absent_ids:
        if rid not in available:
            available[rid] = check_availability(rid, observed_at)
            obs["availability_checks"] = available
    for rid, check in available.items():
        if check.get("http_status") == 401:
            for row in rows:
                if row["repo_id"] == rid:
                    row["status"] = "GATED_OR_PRIVATE"
                    row["availability"] = "gated_or_private"
                    row["availability_http_status"] = 401
                    row["availability_checked_at"] = check.get("checked_at", observed_at)
                    row["next"] = "Gated/private: metadata unavailable (HTTP 401); retain row"
                    break

    missing = sorted(listing_set - existing_set)
    rows_before = len(rows)
    old_cov = json.load(open(COVERAGE)) if COVERAGE.exists() else {}
    same_observation = bool(old_cov) and old_cov.get("observed_at") == observed_at
    if same_observation:
        previous_count = old_cov.get("coverage", {}).get("previous", rows_before)
        newly_seen_count = old_cov.get("coverage", {}).get("newly_seen", len(missing))
    else:
        previous_count = rows_before
        newly_seen_count = len(missing)
    for rid in missing:
        rows.append(new_row(rid, date))

    jsonl_bytes = (
        "\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows)
        + "\n"
    ).encode()
    inventory_blob_sha = git_blob_sha(jsonl_bytes)

    all_prior = list(old_cov.get("prior_coverage_snapshots", []))
    if old_cov.get("previous_coverage_snapshot"):
        all_prior.append(old_cov["previous_coverage_snapshot"])
    if old_cov:
        all_prior.append(snapshot_of(old_cov))
    # Keep strictly earlier snapshots, newest first, no duplicates.
    prior = []
    seen = set()
    for snap in sorted(all_prior, key=lambda s: s.get("observed_at", ""), reverse=True):
        if snap.get("observed_at", "") >= observed_at:
            continue
        key = json.dumps(snap, sort_keys=True)
        if key not in seen:
            seen.add(key)
            prior.append(snap)

    gated = [
        {
            "repo_id": rid,
            "http_status": check["http_status"],
            "checked_at": check.get("checked_at", observed_at),
        }
        for rid, check in sorted(available.items())
        if check.get("http_status") == 401
    ]
    absent_checked = [
        {
            "repo_id": rid,
            "http_status": check.get("http_status"),
            "base_model_tags": check.get("base_model_tags"),
            "checked_at": check.get("checked_at", observed_at),
        }
        for rid, check in sorted(available.items())
        if rid in absent_ids
    ]

    listing_only = sum(1 for r in rows if r.get("screening_depth") == "listing_only")
    coverage = {
        "date": date,
        "observed_at": observed_at,
        "baseline": (
            old_cov.get("baseline")
            if same_observation
            else f"{old_cov.get('date', 'previous')} persisted inventory ({previous_count} rows)"
        ),
        "coverage": {
            "request": obs["request"],
            "http_status": obs["http_status"],
            "api": (
                f"available: GET {obs['request']} -> HTTP {obs['http_status']}, "
                f"{len(listing_ids)} unique ids, {obs['pages']} page(s), no rel=next"
            ),
            "api_result": {
                "http_status": obs["http_status"],
                "returned_models": len(models),
                "unique_ids": len(listing_ids),
                "pages": obs["pages"],
                "next_link": obs.get("next_link"),
            },
            "listing_unique_visible": len(listing_ids),
            "unique_visible": len(listing_ids),
            "retained_registry": len(rows),
            "previous": previous_count,
            "newly_seen": newly_seen_count,
            "listing_absent_retained": len(absent_ids),
            "removed_confirmed": 0,
            "removals_assessed": False,
            "listing_only": listing_only,
            "sampled_of": None,
            "enumeration_complete": True,
            "descendant_traversal": "incomplete",
            "complete": False,
            "artifact_dedup": "incomplete",
        },
        "gated_ids": gated,
        "listing_absent_retained": absent_checked,
        "inventory_blob_sha": inventory_blob_sha,
        "method": (
            f"Single listing observation: GET {obs['request']} -> HTTP {obs['http_status']}, "
            f"{len(listing_ids)} unique model ids in {obs['pages']} page(s), no rel=next. "
            f"Repository-ID union: preserved {previous_count} prior rows in order, appended "
            f"{newly_seen_count} missing listing ids at listing_only screening depth "
            f"(status NEEDS_METADATA, revision_sha null), retained {len(absent_ids)} historical "
            "rows absent from the current listing (no deletion based on listing absence). "
            "Absent rows were checked via GET https://huggingface.co/api/models/<repo_id>: "
            "HTTP 401 recorded as GATED_OR_PRIVATE, HTTP 200 recorded as listing-view drift. "
            "Descendant traversal and artifact dedup remain incomplete. Speculation and "
            "recurrence separately classified. Scores preliminary, not measured accuracy. "
            "Both registry files emitted by scripts/qwen4_lora_registry.py from this one "
            "observation; inventory_blob_sha is the git blob hash of the emitted JSONL."
        ),
        "previous_coverage_snapshot": prior[0] if prior else old_cov.get("previous_coverage_snapshot"),
        "prior_coverage_snapshots": prior[1:] if prior else [],
        "material_updates": sorted(
            set(old_cov.get("material_updates", []))
            | {
                f"Completed filter-listing enumeration ({len(listing_ids)} unique ids, HTTP "
                f"{obs['http_status']}); added {newly_seen_count} missing ids at listing-only depth; "
                f"{len(gated)} absent ids reconciled as gated (HTTP 401); generated both registry "
                "files deterministically with computed inventory_blob_sha"
            }
        ),
        "sources": [
            LISTING_URL,
            "https://github.com/Helminiak/LLM-Setup/issues/36#issuecomment-7662717694",
            "https://github.com/Helminiak/LLM-Setup/issues/25#issuecomment-7655005378",
            "https://github.com/Helminiak/LLM-Setup/issues/36#issuecomment-7667150812",
            "https://github.com/Helminiak/hermes-supervisor-profile/issues/15#issuecomment-7755714569",
        ],
        "next": "Independent non-author exact-head review; future updates regenerate both files with scripts/qwen4_lora_registry.py.",
    }

    if args.save_observation:
        Path(args.save_observation).write_text(json.dumps(obs, indent=2) + "\n")

    if not args.dry_run:
        REGISTRY.write_bytes(jsonl_bytes)
        COVERAGE.write_text(json.dumps(coverage, indent=2, ensure_ascii=False) + "\n")
        # Read back the exact bytes and verify the computed binding.
        actual = git_blob_sha(REGISTRY.read_bytes())
        if actual != inventory_blob_sha:
            raise SystemExit("inventory_blob_sha mismatch after write")
    print(
        json.dumps(
            {
                "date": date,
                "observed_at": observed_at,
                "listing_ids": len(listing_ids),
                "rows_before": previous_count,
                "rows_after": len(rows),
                "newly_added": len(missing),
                "gated": [g["repo_id"] for g in gated],
                "inventory_blob_sha": inventory_blob_sha,
                "dry_run": args.dry_run,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
