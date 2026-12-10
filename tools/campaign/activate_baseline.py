#!/usr/bin/env python3
"""Activate BASE-GSQ-002 as the recorded lane generation.

Guard rules this respects:
  * the activation is one atomic edit set: the baseline's own lane map must name the
    units that actually serve the fleet, or the guard's port->unit binding authorises
    the wrong services;
  * nothing here touches a running process.  ACTIVE binds authorisation records, not
    listeners.  Rollback is writing the previous name back (printed below).
  * the acceptance digest is embedded so the grant is bound to the exact file.

Run with --apply to write; without it, prints the intended change and exits.
"""
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone

BASELINES = "/home/joe/wt-guard-20261209/configs/baselines"
TARGET = "BASE-GSQ-002"
ACCEPTANCE = ("/home/joe/wt-model-storage-20261208/results/dual-gpu-ab-2026-12-07/"
              "endurance-002/acceptance/POSTRUN-ACCEPTANCE-20261209T194238.json")
LIVE_LANES = [
    {"unit": "basalt-gpu0.service", "port": 19297,
     "role": "primary worker lane (Basalt NVFP4)"},
    {"unit": "gsq-lane-gpu1-mtp002.service", "port": 18999,
     "role": "specialist lane (IQ3_S + MTP-patched foundation + Pi-Agent v3)"},
]


def sha256_path(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(8 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main():
    apply = "--apply" in sys.argv
    active_path = os.path.join(BASELINES, "ACTIVE")
    previous = open(active_path).read().strip() if os.path.exists(active_path) else None
    base = os.path.join(BASELINES, TARGET)
    lanes_path = os.path.join(base, "lanes.json")
    manifest_path = os.path.join(base, "manifest.json")

    acc_sha = sha256_path(ACCEPTANCE)
    acc = json.load(open(ACCEPTANCE))
    if acc.get("verdict") != "ACCEPTED":
        print(f"REFUSED: acceptance verdict is {acc.get('verdict')!r}")
        return 1

    # The grant must survive the campaign worktree being moved or pruned, so the
    # acceptance lands inside the baseline it authorises and the digest names that copy.
    durable = os.path.join(base, "acceptance-20261210.json")
    if apply or os.path.exists(durable):
        if apply:
            shutil.copy2(ACCEPTANCE, durable)
        acc_sha = sha256_path(durable)
    ACCEPTANCE_REF = durable if apply else ACCEPTANCE

    lanes = json.load(open(lanes_path))
    lanes["lanes"] = LIVE_LANES
    lanes["note"] = ("the lane generation BASE-GSQ-002 is served by. Names the units that actually "
                     "serve :19297 and :18999 as of activation; a lane map that names a superseded "
                     "unit authorises the wrong service and is refused by the guard.")

    manifest = json.load(open(manifest_path))
    manifest["manifest_version"] = "1.0.0-active"
    manifest["frozen_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    manifest["designation"]["status"] = "ACTIVE baseline (recorded lane generation for the handover guard)"
    manifest["designation"]["production_acceptance"] = (
        f"GRANTED 2026-12-09 by endurance interval 2026-12-09T20:39:14Z..2026-12-10T00:39:18Z "
        f"through the guarded production endpoints; acceptance {os.path.basename(ACCEPTANCE)} "
        f"sha256 {acc_sha}")
    manifest["designation"]["supersedes"] = "BASE-GSQ-001"
    manifest["acceptance_evidence"]["postrun_acceptance"] = {
        "path": ACCEPTANCE_REF,
        "sha256": acc_sha,
        "verdict": acc.get("verdict"),
        "interval": "2026-12-09T20:39:14Z..2026-12-10T00:39:18Z",
        "hours_declared": 4.0,
        "graded": 59, "accepted": 45, "transport_failures": 0, "truncated_graded": 0,
        "pid_changes": 0, "dead_threads": 0,
    }
    manifest["open_gates"] = [
        "engine revision is 137 commits behind upstream b13111 (installed binary 3c95726a is upstream "
        "commit 72a780e6a); untested, and CUDA 13.2 miscompiles IQ3_S on sm_120 so any rebuild must use "
        "CUDA 12.8/13.0 and pass test-backend-ops first",
    ]
    manifest["closed_gates"] = [
        {"gate": "guard routes :19097 -> :18997 while Basalt serves :19297",
         "resolution": "measured 2026-12-09: :19097 upstream is http://127.0.0.1:19297 (live, 200); "
                       ":19098 upstream is :18999 (live, 200); :18997 has no listener"},
        {"gate": "handover guard bound to the previous lane generation and a stale acceptance record",
         "resolution": "tools/campaign/release_record.py resolves the baseline from ACTIVE and reads the "
                       "units from its lanes.json instead of pinning BASE-GSQ-001 and a superseded unit "
                       "list; acceptance for this interval exists and is bound by digest"},
        {"gate": "no production acceptance",
         "resolution": f"GRANTED, acceptance sha256 {acc_sha}"},
    ]

    print(f"previous ACTIVE : {previous}")
    print(f"new ACTIVE      : {TARGET}")
    print(f"lanes           : {json.dumps(LIVE_LANES, indent=1)}")
    print(f"acceptance      : {os.path.basename(ACCEPTANCE)} sha256 {acc_sha}")
    print(f"open gates left : {len(manifest['open_gates'])}")
    print(f"rollback        : echo {previous} > {active_path}")

    if not apply:
        print("\n(dry run; pass --apply to write)")
        return 0

    for p in (lanes_path, manifest_path):
        shutil.copy2(p, p + ".pre-activation-20261210")
    with open(lanes_path, "w") as f:
        json.dump(lanes, f, indent=1)
        f.write("\n")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=1)
        f.write("\n")
    with open(active_path, "w") as f:
        f.write(TARGET + "\n")
    print("\napplied. ACTIVE now names", open(active_path).read().strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
