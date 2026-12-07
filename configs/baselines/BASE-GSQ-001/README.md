# BASE-GSQ-001 — frozen engineering baseline

Immutable, version-controlled, recoverable reference configuration for Qwen4-35B-A3B
GSQ-RCO IQ3_S on the 5090FE host. Designated by owner directive
(`OWNER_GSQ_BASELINE_DUAL_GPU_20261207_V3`, issue #36 comment 7497356863).

**This is a comparison reference, not formal production acceptance.** Issue #25 release
gates and protected HOLDs remain open (§5).

    manifest.json     full machine-readable record (artifacts, runtime, settings, rollback)
    launch.sh         exact lane launch, parameterised by GPU / port / ctx
    verify.sh         deterministic readback: hashes, binary, /props, cgroup
    rollback.sh       restore the IQ4_XS reference lane on GPU0
    MANIFEST.sha256   checksums of the three files above

## Frozen identity

| field | value |
|---|---|
| foundation | IQ3_S, 16,613,949,728 B, sha256 `8f6eca99…eb6e` |
| engram / PLE | BF16, 40,960,917,696 B, sha256 `7acac59c…ad49` |
| mmproj | BF16, 902,822,048 B, sha256 `93d26db1…d69a` |
| engine | llama.cpp `72a780e6a`, `build-sm120`, binary sha256 `3c95726a…c5e4` |
| context | 262144 |
| KV | FP16 K/V, flash attention on |
| MTP | draft-mtp, depth 2 |
| sampler | temp 1.0, top_p 0.95, top_k 20, min_p 0.0, presence 0, frequency 0, repeat 1.0 |
| reasoning | xhigh, **no artificial cap** |
| completion | 16384 floor, 24576 for demanding tasks, higher when the window permits |
| batch / ubatch | 2048 / 512 |
| LoRA | none |
| storage | NVMe (`/home/joe/models`) |

Verified at freeze time from the live server: `GET /props` reported exactly the sampler
chain and penalties above with `n_ctx=262144`. `repeat_penalty` is 1.0 at runtime and is
*not* the llama.cpp default of 1.1 — this was read from the server, not assumed.

## Why the file is named `…-00001-of-00002.gguf`

The published artifact is a single 16.61 GB file carrying the complete foundation under a
sharded-looking name. No `00002` shard exists for the foundation and none is required. The
40.96 GB BF16 engram table is a separate `--ple` input, not a second shard.

## Launch

    systemd-run --user --unit=gsq-iq3s-262144 \
      -p MemoryMax=16G -p MemorySwapMax=16G \
      /home/joe/models/gsq-iq3/lane-gsq-iq3s.sh 262144 \
        --spec-type draft-mtp --spec-draft-n-max 2

The 16 GiB cgroup is mandatory. A 4 GiB worker-scope cgroup silently OOM-killed this lane
on 2026-12-07 (kernel journal: `anon-rss 3.90 GB + file-rss 1.12 GB` against
`memory.max=4294967296`) and the failure initially looked like a VRAM/context defect.
Sustained ~240K-token traffic needs ~8 GiB host resident.

## Verify

    configs/baselines/BASE-GSQ-001/verify.sh [port]

Checks binary hash, foundation/engram/mmproj sizes, llama.cpp commit, and the live
`/props` sampler contract. Full 57 GB re-hash runs only outside a frozen measurement
interval (`verify.sh --rehash`) — reading 57 GB from NVMe during a latency qualification
contaminates its disk-read and decode-rate numbers.

## Rollback

    configs/baselines/BASE-GSQ-001/rollback.sh

Restores `qwen4-lane-gpu0-nvme.service` (IQ4_XS + Q8 engram, ctx 131072, no speculation)
with hashes recorded in `manifest.json`. IQ4_XS is retained as the rollback reference and
is deliberately **not** the default experiment comparator.

## Known divergences at freeze

1. **DIV-01 — guard reasoning ceiling.** `tools/qwenguard/qwenguard.py` overwrites
   `reasoning_budget_tokens` on every proxied request with the allocator's value;
   `QG_MAX_REASONING` defaults to 16384. Requests that do not name a budget are therefore
   ceiling-ed at 16384 reasoning tokens even though live completions have reached 42,244.
   This contradicts "no artificial reasoning cap" for demanding tasks. The fix is prepared
   but **not applied during the frozen interval** — restarting either guard changes the
   frozen configuration and invalidates the run.
2. **DIV-02 — open correctness regression.** `h1_ledger_parse` subtest 3 returns
   `COUNT: 3` where 2 is correct. Reproduced. Baseline designation does not close it;
   production acceptance stays withheld.
3. **DIV-03 — full re-hash outstanding** (deferred for IO-contamination reasons, above).

## Changing this baseline

Do not edit this directory to reflect a new configuration. Freeze a new directory
(`BASE-GSQ-002`, …) with its own checksums and record the transition, so the previous
baseline stays recoverable and matched comparisons stay meaningful.
