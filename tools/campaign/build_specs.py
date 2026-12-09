#!/usr/bin/env python3
"""Generate the experiment spec set from one table, so every arm differs from the baseline in
exactly one declared variable and carries its own rollback and pre-registered expectation.

Ports: GPU0 lane 18997, GPU1 lane 18999, matching BASE-GSQ-001. A "request" arm runs against an
already-serving lane and changes only per-request sampling, so it needs no restart and no lease.
"""
import hashlib
import json
import os

from paths import ROOT, BASE, location
from checkrun import check_env, expand

OUT = location("CAMPAIGN_SPECS", ROOT / "tools/campaign/specs")
BASELINE = location("CAMPAIGN_MANIFEST", os.path.join(BASE, "manifest.json"))
SUITE = "${CAMPAIGN_ROOT}/tools/campaign/suites/eng-core.jsonl"
D = "${CAMPAIGN_MODELS}/gsq-iq3"
BIN = "${CAMPAIGN_BINARY}"
MMPROJ = f"{D}/mmproj-Qwen4-35B-A3B-BF16.gguf"
IQ3S = f"{D}/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf"
XXS = "${CAMPAIGN_MODELS}/gsq-iq3-xxs/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf"
PLE_BF16 = f"{D}/ngram/Qwen4-35B-A3B-ngram-BF16.gguf"
# Hashes are prefixes, long enough to be identity at this scale. Declaring them matters: HF main
# now serves an IQ3_S whose oid is 4177fa74…, a later re-release, while BASE-GSQ-001 froze
# 8f6eca99… from revision 59927ab1. A fresh download from main would silently become a different
# model, so an arm that cannot re-verify its own artifacts must refuse to run.
SHA_MODEL = "8f6eca998b30c253"
SHA_PLE_BF16 = "7acac59cc1bc60d7"
SHA_PLE_Q8 = "537fac733dd30320"
SHA_MMPROJ = "93d26db1c905ea7f"
SHA_MODEL_XXS = "6c9edd5ee7913f23"
PLE_Q8 = f"{D}/ngram/Qwen4-35B-A3B-ngram-Q8_0.gguf"
KVLINK = "${CAMPAIGN_MODELS}/loras/kvlink_glue_dpo_v4_nomoe.gguf"
PI_FUSED = "${CAMPAIGN_MODELS}/loras/converted/qwen4-pi-hermes-concise-fused-qkvgate.gguf"
PI_V3 = "${CAMPAIGN_MODELS}/loras/qwen4-pi-agent-v3-lora-f16.gguf"


def base(**kw):
    s = {
        "binary": BIN, "model": IQ3S, "ple": PLE_BF16, "mmproj": MMPROJ,
        "alias": "exp-local", "ctx": 262144, "batch": 2048, "ubatch": 512,
        "cache_k": "f16", "cache_v": "f16", "spec_draft_n_max": 2,
        "reasoning_effort": "xhigh", "memory_max": "16G",
        # 4, not 2: the published arms carry 24 rows (6 tasks x 4 repeats). A generator that writes 2
        # produces 12-row arms that cannot be compared with them.
        "suite": SUITE, "repeats": 4,
        "artifacts": {"model": SHA_MODEL, "ple": SHA_PLE_BF16, "mmproj": SHA_MMPROJ},
        "sampling": {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0},
    }
    s.update(kw)
    return s


def spec(sid, lane, variable, control, expect, **kw):
    s = base(**kw)
    s.update({"id": sid, "lane": lane, "variable": variable, "control": control,
              "pre_registered_expectation": expect})
    s["rollback"] = {"baseline": "BASE-GSQ-001", "manifest_sha256": MANIFEST_SHA,
                     "restore": "configs/baselines/BASE-GSQ-001/launch.sh 1 18999"}
    return s


MANIFEST_SHA = hashlib.sha256(open(BASELINE, "rb").read()).hexdigest()
SPECS = [
    # ---- control -------------------------------------------------------------------------
    # Every arm needs this: same artifacts, same argv, no adapter. Without it an "improvement"
    # cannot be separated from run-to-run variance, and the two arms that just ran differed in two
    # variables at once (engram AND adapter), which is not a comparison at all.
    spec("exp-00-baseline", "gpu0", "nothing — the immutable reference run", "n/a",
         "establishes the noise floor every other arm must beat", mode="server", gpu=0, port=18997),

    # ---- GPU0: inference and configuration ------------------------------------------------
    spec("exp-02-effort-low", "gpu0", "reasoning_effort=low (per request)",
         "exp-02-effort-xhigh", "fewer reasoning tokens per accepted task at equal first-pass rate",
         mode="request", gpu=0, port=18997, sampling={"reasoning_effort": "low"}),
    spec("exp-02-effort-high", "gpu0", "reasoning_effort=high (per request)",
         "exp-02-effort-xhigh", "midpoint between low and xhigh, not a duplicate of either",
         mode="request", gpu=0, port=18997, sampling={"reasoning_effort": "high"}),
    spec("exp-02-effort-xhigh", "gpu0", "reasoning_effort=xhigh (per request)",
         "BASE-GSQ-001", "control arm; the baseline value, repeated for matched comparison",
         mode="request", gpu=0, port=18997, sampling={"reasoning_effort": "xhigh"}),
    spec("exp-05-temp-0.3", "gpu0", "temperature=0.3", "exp-05-temp-1.0",
         "lower variance across repeats; accepted-rate change tells us whether diversity helps",
         mode="request", gpu=0, port=18997, sampling={"temperature": 0.3}),
    spec("exp-05-temp-0.6", "gpu0", "temperature=0.6", "exp-05-temp-1.0",
         "intermediate variance", mode="request", gpu=0, port=18997,
         sampling={"temperature": 0.6}),
    spec("exp-05-temp-0.8", "gpu0", "temperature=0.8", "exp-05-temp-1.0",
         "intermediate variance", mode="request", gpu=0, port=18997,
         sampling={"temperature": 0.8}),
    spec("exp-05-temp-1.0", "gpu0", "temperature=1.0 (baseline)", "BASE-GSQ-001",
         "control; establishes the repeat-to-repeat noise floor this campaign must beat",
         mode="request", gpu=0, port=18997, sampling={"temperature": 1.0}),
    spec("exp-08-iq3xxs", "gpu0", "foundation IQ3_XXS instead of IQ3_S", "BASE-GSQ-001",
         "smaller artifact, faster prefill; unacceptable if first-pass rate drops",
         mode="server", gpu=0, port=18997, model=XXS,
         artifacts={"model": SHA_MODEL_XXS, "ple": SHA_PLE_BF16, "mmproj": SHA_MMPROJ}),
    spec("exp-08-q8engram", "gpu0", "engram Q8_0 instead of BF16", "BASE-GSQ-001",
         "half the engram resident set; must not change accepted rate, only memory and swap",
         # 16G, not less: the engram is 21.76 GB mmapped and its resident share counts against the
         # cgroup. A 4 GiB cap has OOM-killed this model before; a 12G guess would be self-inflicted.
         mode="server", gpu=0, port=18997, ple=PLE_Q8, memory_max="16G",
         artifacts={"model": SHA_MODEL, "ple": SHA_PLE_Q8, "mmproj": SHA_MMPROJ}),
    spec("exp-09-mtp-off", "gpu0", "MTP disabled", "exp-09-mtp-d2",
         "isolates the speculative-decoding contribution; slower decode expected", mode="server",
         gpu=0, port=18997, spec_draft_n_max=0),
    spec("exp-09-mtp-d1", "gpu0", "MTP depth 1", "exp-09-mtp-d2",
         "half the draft cost; acceptance rate of the draft decides whether it pays",
         mode="server", gpu=0, port=18997, spec_draft_n_max=1),
    spec("exp-09-mtp-d3", "gpu0", "MTP depth 3", "exp-09-mtp-d2",
         "more tokens per draft step; a drop in acceptance shows diminishing returns",
         mode="server", gpu=0, port=18997, spec_draft_n_max=3),
    spec("exp-16-ctx-65536", "gpu0", "ctx 65536", "exp-16-ctx-262144",
         "KV cache pressure relief; a regression in long-context retrieval is the ask",
         mode="server", gpu=0, port=18997, ctx=65536),
    spec("exp-16-ctx-131072", "gpu0", "ctx 131072", "exp-16-ctx-262144",
         "the midpoint tier the GPU0 qualification lane actually ran", mode="server",
         gpu=0, port=18997, ctx=131072),
    spec("exp-17-batch-1024-256", "gpu0", "batch 1024 / ubatch 256", "BASE-GSQ-001",
         "lower prefill batch affects memory and prefill throughput only", mode="server",
         gpu=0, port=18997, batch=1024, ubatch=256),
    spec("exp-17-batch-4096-1024", "gpu0", "batch 4096 / ubatch 1024", "BASE-GSQ-001",
         "higher prefill batch; watch VRAM and prefill t/s", mode="server",
         gpu=0, port=18997, batch=4096, ubatch=1024),

    # ---- GPU1: intelligence and adapters ---------------------------------------------------
    spec("exp-03-kvlink-s1.0", "gpu1", "KVLink Glue DPO v4 at scale 1.0", "BASE-GSQ-001",
         "engine-task acceptance change with no routing change; adapter touches no expert "
         "tensors, so any large swing is a red flag rather than a win",
         mode="server", gpu=1, port=18999, adapter={"path": KVLINK, "scale": 1.0}),
    spec("exp-03-kvlink-s0.35", "gpu1", "KVLink at scale 0.35", "exp-03-kvlink-s1.0",
         "partial-strength curve; 0.35 and 1.0 should differ monotonically if the adapter helps",
         mode="server", gpu=1, port=18999, adapter={"path": KVLINK, "scale": 0.35}),
    spec("exp-03-kvlink-s0.15", "gpu1", "KVLink at scale 0.15", "exp-03-kvlink-s1.0",
         "near-noise arm; if this equals 1.0 the adapter is not being applied",
         mode="server", gpu=1, port=18999, adapter={"path": KVLINK, "scale": 0.15}),
    spec("exp-01-pi-fused-s0.5", "gpu1", "Pi/Hermes concise, fused conversion, scale 0.5",
         "BASE-GSQ-001",
         "the converted adapter must load and must not reproduce the unmerged file's behaviour; "
         "scale 0.5 first because the fusion is exact but its effect on quality is unknown",
         mode="server", gpu=1, port=18999, adapter={"path": PI_FUSED, "scale": 0.5}),
    spec("exp-01-pi-fused-s1.0", "gpu1", "Pi/Hermes concise, fused conversion, scale 1.0",
         "raw pi-v3 @ 1.0",
         "the row-order test: same weights, different packaging (440 tensors vs 250). Agreement on "
         "the suite means the fusion is behaving; divergence beyond noise means the rows are wrong",
         mode="server", gpu=1, port=18999, adapter={"path": PI_FUSED, "scale": 1.0}),
    spec("exp-01-pi-v3-s1.0", "gpu1", "Pi-Agent v3 LoRA at scale 1.0", "BASE-GSQ-001",
         "the author reports 1.86x faster completion at equal acceptance (17/20). If acceptance is "
         "unchanged and wall time per accepted task falls, this is a real efficiency win; if "
         "acceptance drops, the speed claim is bought with correctness. 250/250 targets resolve, "
         "no conversion needed; mixed ranks mean scale 1.000 on rank-64 and 2.000 on rank-32",
         mode="server", gpu=1, port=18999, adapter={"path": PI_V3, "scale": 1.0}),
    spec("exp-10-reasoning-efficiency", "gpu1", "reasoning output measured per accepted task",
         "exp-02-effort-xhigh",
         "efficiency arm: same arm, different KPI — reasoning tokens and wall time per accepted "
         "task rather than decode speed",
         mode="request", gpu=1, port=18999, sampling={"reasoning_effort": "xhigh"}),
]


def main():
    os.makedirs(OUT, exist_ok=True)
    ids = set()
    for s in SPECS:
        if s["id"] in ids:
            raise SystemExit(f"duplicate spec id {s['id']}")
        ids.add(s["id"])
        if not os.path.exists(expand(s["suite"], check_env())):
            raise SystemExit(f"missing suite {s['suite']}")
        # a server arm must declare exactly one structural difference; a request arm one sampling key
        structural = {k for k in ("model", "ple", "ctx", "batch", "ubatch", "adapter")
                      if s.get(k) != base().get(k)}
        # batch and ubatch are one variable: ubatch must stay <= batch, so a tier change moves
        # both. Counting them separately would forbid the experiment this campaign wants.
        if "batch" in structural:
            structural.discard("ubatch")
        if s["mode"] == "server" and len(structural) > 1:
            raise SystemExit(f"{s['id']}: changes {sorted(structural)} at once")
        if s["mode"] == "request" and len(s["sampling"]) != 1:
            raise SystemExit(f"{s['id']}: request arm must vary exactly one sampling key")
        json.dump(s, open(os.path.join(OUT, s["id"] + ".json"), "w"), indent=1)
    print(f"wrote {len(SPECS)} specs to {OUT}")
    print(f"server arms: {sum(1 for s in SPECS if s['mode']=='server')}   "
          f"request arms: {sum(1 for s in SPECS if s['mode']=='request')}")
    print(f"baseline manifest sha {MANIFEST_SHA}")


if __name__ == "__main__":
    main()
