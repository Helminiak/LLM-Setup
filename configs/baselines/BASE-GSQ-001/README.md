# BASE-GSQ-001 — frozen engineering baseline

Immutable, version-controlled, recoverable reference configuration for Qwen4-35B-A3B
GSQ-RCO IQ3_S on the 5090FE host. Designated by owner directive
(`OWNER_GSQ_BASELINE_DUAL_GPU_20261207_V3`, issue #36 comment 7497356863).

**This is a comparison reference, not formal production acceptance.** Issue #25 release
gates and protected HOLDs remain open (§5).

    manifest.json     full machine-readable record (artifacts, runtime, settings, rollback)
    launch.sh         exact lane launch: explicit GPU and port; refuses a busy or leased port
                      and anything the handover guard does not authorise
    verify.sh         deterministic readback: hashes, binary, /props, cgroup
    rollback.sh       restore the IQ4_XS reference lane on GPU0
    tools/lane_gate.sh  read-only port/lease/guard checks shared by launch.sh and rollback.sh
    tests/            guard rejection paths and the rollback no-write harness
    MANIFEST.sha256   checksums of every file in this directory except itself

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

    configs/baselines/BASE-GSQ-001/verify.sh [port] [--rehash]

`verify.py` (called by the wrapper) resolves the pid listening on the port, hashes
`/proc/<pid>/exe`, reads `/proc/<pid>/cmdline` and asserts the full argv contract, then
checks the live `/props` sampler and the serving cgroup. Files on disk are not evidence
that the running process matches them — the first version of this verifier checked only
disk and could PASS a differently configured process.

Exit codes: **0 PASS** (everything, including artifact hashes, verified), **2 PARTIAL**
(structural, argv, sampler and process checks pass but the 57 GB hashes were skipped),
**1 FAIL**, **3 EXCEPTION** (`--allow-pid-mismatch` waived the binary identity check; never a
pass, whatever else verified). A PARTIAL is not a PASS: same-size corruption is invisible without a hash.

`--rehash` reads 57 GB, so it runs only outside a frozen measurement interval — that IO
contaminates latency and disk-read numbers.

Archived launch dependencies live in `units/` (the IQ4_XS rollback unit, the GPU1 guard
unit, and the lane launcher) and are checksummed in `MANIFEST.sha256`, so rollback no
longer depends on untracked state.

Note on penalties: `manifest.json` `configuration.penalties.build_default` records this
build's defaults (`repeat_penalty` 1.0 observed via `/props`; `repeat_last_n` 64 not
independently observed). `verify.py` reads them from there: an absent flag is WARN only when
that recorded default equals the baseline, otherwise FAIL; a passed flag must equal the baseline.
`launch.sh` now passes both explicitly — a rebuild that changed those defaults would
otherwise silently change sampling.

## Rollback

    configs/baselines/BASE-GSQ-001/rollback.sh

Restores `qwen4-lane-gpu0-nvme.service` (IQ4_XS + Q8 engram, ctx 131072, no speculation,
reasoning effort high) with hashes recorded in `manifest.json`. All checks run read-only first —
port ownership on any address (fail-closed when ambiguous), qualification lease, handover
guard — and only then is that single unit installed (never overwriting a differing file) and
started with `start`, not `enable`. `tests/test_rollback_nowrite.py` proves a refused run writes
nothing. IQ4_XS is retained as the rollback reference and
is deliberately **not** the default experiment comparator.

## Known divergences at freeze

Recorded in `manifest.json` under `known_open_divergences`; found by independent review or by
this session's verification. v1.1.0 corrects DIV-04 and DIV-05.

1. **DIV-01 — guard reasoning ceiling.** `qwenguard.py` overwrote `reasoning_budget_tokens`
   on every proxied request with the allocator's value; `QG_MAX_REASONING` defaulted to
   16384, and 141 of 4,633 proxied requests were pinned exactly at that ceiling. This
   contradicts "no artificial reasoning cap" for demanding tasks. What is *not* established
   is that any specific accepted task was truncated by it — a completion-token total cannot
   prove a reasoning ceiling bound; that needs a matched run at a higher budget. A fix is
   proposed in open, unmerged PR #45 (import PR #50); it is **not on main and not applied to the
   running guards**, because a restart
   changes the frozen configuration.
2. **DIV-02 — open correctness regression.** `h1_ledger_parse` subtest 3 returns
   `COUNT: 3` where 2 is correct. Reproduced. Baseline designation does not close it;
   production acceptance stays withheld.
3. **DIV-03 — full re-hash outstanding** (deferred for IO-contamination reasons, above).
4. **DIV-04 — stale frozen checksum (fixed).** `launch.sh` was edited after `MANIFEST.sha256`
   was generated, so the recorded launcher hash did not match the file. Found by independent
   review, confirmed by recomputation, and corrected by regenerating the checksums.
5. **DIV-05 — verifier did not check the serving process (fixed).** The previous `verify.sh`
   hashed the binary on disk and read `/props` without linking either to the listening pid.
   `verify.py` now does.
6. **DIV-07 — guard postdates the freeze.** `tools/handover_guard.py` was written and revised
   after `frozen_utc`; its checksum attests the shipped file, not part of the frozen configuration.

## Changing this baseline

Do not edit this directory to reflect a new configuration. Freeze a new directory
(`BASE-GSQ-002`, …) with its own checksums and record the transition, so the previous
baseline stays recoverable and matched comparisons stay meaningful.
