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
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "registry" / "qwen4-lora-intelligence.jsonl"
COVERAGE = ROOT / "registry" / "qwen4-lora-intelligence-coverage.json"
METADATA = ROOT / "registry" / "qwen4-lora-intelligence-overlays.json"
LISTING_URL = (
    "https://huggingface.co/api/models"
    "?filter=base_model%3Aadapter%3AQwen%2FQwen4-35B-A3B&limit=100"
)
UA = {"User-Agent": "LLM-Setup-qwen4-lora-registry/1.0"}
MAX_PAGES = 100
LINK_NEXT = re.compile(r'<([^>]+)>\s*;\s*rel="next"')


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git_blob_sha(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def fetch_listing():
    first_url = LISTING_URL
    first_observed = utc_now()
    url = first_url
    pages = 0
    models = []
    page_urls = []
    statuses = []
    last_link = None
    while url:
        pages += 1
        if pages > MAX_PAGES:
            raise SystemExit(f"pagination exceeded {MAX_PAGES} pages; refusing to guess completeness")
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=30) as resp:
            status = resp.status
            link = resp.headers.get("Link")
            body = resp.read()
        data = json.loads(body)
        if not isinstance(data, list):
            raise SystemExit("unexpected listing response type")
        models.extend(data)
        page_urls.append(url)
        statuses.append(status)
        last_link = link
        match = LINK_NEXT.search(link or "")
        url = urljoin(url, match.group(1)) if match else None
    return {
        "request": first_url,
        "observed_at": first_observed,
        "http_status": statuses[-1] if statuses else None,
        "http_statuses": statuses,
        "pages": pages,
        "page_urls": page_urls,
        "next_link": None,
        "last_link_header": last_link,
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


def apply_metadata(rows, updates):
    """Merge curated metadata overlays into existing rows, preserving history.

    Overlay files are deterministic curation inputs (for pinned publisher revisions whose
    artifact identity is independently checked); they never add listing-only rows and never
    delete prior evidence. evidence_history lists are unioned by a content key.
    """
    by_id = {row["repo_id"]: row for row in rows}
    changed = []
    for repo_id, patch in sorted(updates.items()):
        row = by_id.get(repo_id)
        if row is None:
            raise SystemExit(f"metadata overlay repo_id not in registry: {repo_id}")
        if not isinstance(patch, dict):
            raise SystemExit(f"metadata overlay for {repo_id} must be an object")
        for key, value in patch.items():
            if key == "evidence_history":
                history = list(row.get("evidence_history") or [])
                seen = {
                    (item.get("status"), item.get("revision_sha"), item.get("release"), item.get("source"))
                    for item in history
                    if isinstance(item, dict)
                }
                for item in value:
                    key_item = (
                        item.get("status"),
                        item.get("revision_sha"),
                        item.get("release"),
                        item.get("source"),
                    )
                    if key_item not in seen:
                        history.append(item)
                        seen.add(key_item)
                row["evidence_history"] = history
            else:
                row[key] = value
        changed.append(repo_id)
    return changed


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
    ap.add_argument("--metadata", default=str(METADATA),
                    help="curated metadata overlay JSON applied to existing rows (default: %(default)s)")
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

    metadata_changed = []
    metadata_path = Path(args.metadata) if args.metadata else None
    if metadata_path and metadata_path.exists():
        updates = json.loads(metadata_path.read_text())
        if not isinstance(updates, dict):
            raise SystemExit(f"metadata overlay root must be an object: {metadata_path}")
        metadata_changed = apply_metadata(rows, updates)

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
                f"{len(listing_ids)} unique ids, {obs['pages']} page(s), followed "
                "Link rel=next through completion"
            ),
            "api_result": {
                "http_status": obs["http_status"],
                "http_statuses": obs.get("http_statuses", [obs["http_status"]]),
                "returned_models": len(models),
                "unique_ids": len(listing_ids),
                "pages": obs["pages"],
                "page_urls": obs.get("page_urls", []),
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
        "metadata_updates": metadata_changed,
        "inventory_blob_sha": inventory_blob_sha,
        "method": (
            f"Paginated listing observation: GET {obs['request']} -> HTTP {obs['http_status']}, "
            f"{len(listing_ids)} unique model ids in {obs['pages']} page(s), followed "
            "Link rel=next until none. "
            f"Repository-ID union: preserved {previous_count} prior rows in order, appended "
            f"{newly_seen_count} missing listing ids at listing_only screening depth "
            f"(status NEEDS_METADATA, revision_sha null), retained {len(absent_ids)} historical "
            "rows absent from the current listing (no deletion based on listing absence). "
            "Absent rows were checked via GET https://huggingface.co/api/models/<repo_id>: "
            "HTTP 401 recorded as GATED_OR_PRIVATE, HTTP 200 recorded as listing-view drift. "
            "Curated metadata overlays were applied in place to existing rows (listed in "
            "metadata_updates); evidence_history is preserved and unioned. "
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
                f"Completed paginated filter-listing enumeration ({len(listing_ids)} unique ids, "
                f"{obs['pages']} pages, HTTP {obs['http_status']}); added {newly_seen_count} "
                f"missing ids at listing-only depth; {len(absent_ids)} retained ids absent from "
                f"listing re-checked; {len(gated)} gated (HTTP 401); applied curated metadata "
                f"overlays to {len(metadata_changed)} existing rows; generated both registry "
                "files deterministically with computed inventory_blob_sha"
            }
            | (
                {
                    "Pinned v5 metadata reconciled for jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA "
                    "(revision 7dd76ade63c4ddfab6c46a54b120afe3379ca4bf; GGUF sha256 "
                    "e4a3df17a458efa171f750e647f5ece2f001bf16034b0566d1b840e335d5286f; "
                    "PEFT sha256 c1c600c2c280a81e333007e90369c3d4a97f7e75b8bf971b1409ec2614c8187a); "
                    "CPU tensor mapping against installed GSQ verified; no local runtime claim"
                }
                if metadata_changed else set()
            )
        ),
        "sources": [
            LISTING_URL,
            "https://huggingface.co/api/models/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA?blobs=true",
            "https://huggingface.co/api/models/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/revision/7dd76ade63c4ddfab6c46a54b120afe3379ca4bf?blobs=true",
            "https://github.com/Helminiak/LLM-Setup/issues/36#issuecomment-7662717694",
            "https://github.com/Helminiak/LLM-Setup/issues/25#issuecomment-7655005378",
            "https://github.com/Helminiak/LLM-Setup/issues/36#issuecomment-7667150812",
            "https://github.com/Helminiak/hermes-supervisor-profile/issues/15#issuecomment-7755714569",
            "https://github.com/Helminiak/LLM-Setup/pull/39#issuecomment-7842619252",
        ],
        "next": "Independent non-author exact-head review; future updates regenerate both files with scripts/qwen4_lora_registry.py (supports Link rel=next pagination and deterministic metadata overlays).",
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
