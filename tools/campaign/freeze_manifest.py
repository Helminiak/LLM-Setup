#!/usr/bin/env python3
"""Freeze the qualification manifest for the endurance window.

A frozen manifest is a claim that these exact bytes will be exercised for the whole interval. So it
records the spec files, their digests, the artifact digests they declare, the lane each one runs on,
and the sampling/effort used — and nothing that is decided later.

  freeze_manifest.py --gpu1-spec specs/exp-32-v4-s1.0.json --basalt-effort high \
                     --hours 4 --out results/…/FROZEN-QUALIFICATION-MANIFEST-20261209.json
"""
import argparse
import hashlib
import json
import os

# derived, not hard-coded: these scripts live in <repo>/tools/campaign/, so the repo root is two
# levels up. CAMPAIGN_ROOT overrides it for an out-of-tree run.
ROOT = os.environ.get("CAMPAIGN_ROOT") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gpu1-spec", required=True)
    ap.add_argument("--basalt-effort", default="high")
    ap.add_argument("--basalt-budget", type=int, default=16384)
    ap.add_argument("--hours", type=float, default=4.0)
    ap.add_argument("--probe-interval", type=int, default=600)
    ap.add_argument("--grade-interval", type=int, default=480)
    ap.add_argument("--sample-interval", type=int, default=30)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    spec_path = a.gpu1_spec if os.path.isabs(a.gpu1_spec) else os.path.join(
        ROOT, "tools/campaign", a.gpu1_spec)
    spec = json.load(open(spec_path))
    spec["mode"] = "server"
    man = {
        "campaign": "overnight-model-optimization-2026-12-09",
        "frozen_at": __import__("time").strftime("%Y-%m-%dT%H:%M:%S%z"),
        "hours": a.hours,
        "suite": "tools/campaign/suites/eng-core.jsonl",
        "workdir_root": "/tmp/campaign/endurance",
        "probe_prompt": ("In exact integer arithmetic, state the nearest-rank 95th percentile "
                         "definition for n samples, then give a Python function that returns it "
                         "without interpolation. Keep it short."),
        "probe_tokens": 256,
        "load_workers": 1,
        "load_gap_s": 3.0,
        "load_tokens": 192,
        "load_prompt": ("Summarise, in three sentences, how you would validate an integer ledger "
                        "aggregation for out-of-order records and a half-even VWAP boundary."),
        "min_coverage_fraction": 0.6,
        "probe_interval_s": a.probe_interval,
        "grade_interval_s": a.grade_interval,
        "sample_interval_s": a.sample_interval,
        "lanes": {
            "gpu0-basalt": {
                "kind": "existing", "endpoint": "http://127.0.0.1:19297",
                "model": "qwen4-35b-a3b", "unit": "basalt-gpu0.service",
                "reasoning_effort": a.basalt_effort,
                "budget": a.basalt_budget,
                "basalt_config": sha("/home/joe/engines/basalt-gpu0.json"),
            },
            "gpu1": {
                "kind": "launched", "spec": spec,
                "spec_path": os.path.relpath(spec_path, ROOT),
                "spec_sha256": sha(spec_path),
                "model": "local",
            },
        },
    }
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(man, open(a.out, "w"), indent=1)
    print(json.dumps({k: man[k] for k in ("frozen_at", "hours", "probe_interval_s",
                                          "grade_interval_s", "sample_interval_s")}, indent=1))
    print("gpu1:", man["lanes"]["gpu1"]["spec_path"], man["lanes"]["gpu1"]["spec_sha256"][:16])
    print("basalt cfg sha:", man["lanes"]["gpu0-basalt"]["basalt_config"][:16],
          "effort", a.basalt_effort)
    print("written", a.out)


if __name__ == "__main__":
    main()
