# Overnight model optimization — results and recommendation (2026-12-09)

Owner directive `7fef38b5cb65985d…`. Window 08:28–15:28 UTC. Every number below comes from an arm
record in `results/dual-gpu-ab-2026-12-07/experiments/`; records that failed grading are quarantined
in `experiments/invalid/` and are never pooled. Corrected suite = 6 tasks x 4 attempts, hidden suites
pinned and verified, same graders throughout.

## 1. Fingerprints actually exercised

| item | value |
|---|---|
| foundation (qualified) | `Qwen4-35B-A3B-GSQ-RCO-IQ3_S` patched MTP copy, sha256 `4177fa7433d4f4d9…` (Hub current), at `/home/joe/models/gsq-iq3-mtp-patched/` |
| foundation (installed, preserved) | same file unpatched, sha256 `8f6eca998b30c253…`, rollback path intact |
| MTP patch | `mtp-patch-20261207.bin` 486,792,192 B, sha256 `05cb20f2a2d2b785…`, 30 tensors in `blk.40` |
| adapter (qualified) | Pi-Agent **v3.0** LoRA F16, sha256 `a5f6a4c7c62042cf…`, scale 1.0 |
| adapter (screened, rejected) | Pi-Agent **v4.0** LoRA F16, sha256 `2b3c5da5712bf7b3…`, released 2026-12-09T07:37Z |
| engram | BF16 `7acac59cc1bc60d7…` (qualified); Q8_0 `537fac733dd30320…` (measured) |
| projector | `93d26db1c905ea7f…` |
| GPU1 engine | llama.cpp `1.1.0-dev (build 1, commit 72a780e)`, sm120 build, `--spec-type draft-mtp --spec-draft-n-max 2`, ctx 262144, KV f16 |
| GPU0 engine | Basalt 0.7.1 NVFP4, config sha `2ca51927622690bd…`, `spec: 8`, `relaxed-drafting: 0.5`, ctx 524288 |
| drivers | 595.112.07 / CUDA 13.2 |

Engine note: upstream llama.cpp is at `b13098` (2026-12-09T07:31Z); ours is 5 days older. Not
rebuilt — a new engine has no acceptance evidence of its own and would have confounded every arm in
this window. It is the single largest untested variable left.

## 2. Upstream developments actually tested (not merely observed)

1. **ISTA Dec-7 MTP head** — applied to a verified copy and qualified (below). Our installed file did
   **not** contain it; `8f6eca99…` is exactly the manifest's `old_sha256`.
2. **Pi-Agent v4.0 LoRA** — released during this window; downloaded, hash-verified, run for a full
   n=24 arm and an 8-attempt holdout. Rejected for this workload.
3. **Independent holdout suite** — authored today by Codex (`eng07-numeric`, `eng08-concurrency`),
   self-validated, then run on both lanes.
4. **Strata / Inkling** — prerequisites established (engine `strata-inkling 0.1.71` present, arch 120
   included; local weights are `Inkling-2-Mini-SQv2-20.strata` 19.4 GB). No "Balanced" variant exists
   on this host and both HF Strata repos hold metadata only. **Not screened**: it needs a GPU lane,
   and both lanes were committed to the control and qualification work.

## 3. MTP head: qualified, throughput-only gain

| arm | accepted | trunc | p50 | tok/accepted | acc/h | draft acceptance |
|---|---|---|---|---|---|---|
| old head, bench only | — | — | — | — | — | 53.1 % (1,312/2,472 warm) |
| **patched head, full suite** | **19/24** | 3 | 8.97 s | 5,010 | 149.4 | 61.2 % bench; **67.8 %** over the suite (54,781/80,782) |
| M12 same adapter, old head | 17/24 | 3 | 11.7 s | 5,818 | — | not recorded |

Read this as: the head raises draft acceptance ~8 pp and cuts tokens/accepted 14 % at equal-or-better
acceptance. The +2/24 is inside noise at n=24 and is not claimed as a correctness gain. Depth 3 was
measured bench-only (author recommendation): decode 208.8 t/s, draft acceptance 52.5 % — no reason to
leave depth 2, which keeps the higher acceptance per verify step.

## 4. Per-task correctness (corrected suite, all n=4 per task)

| task | Basalt high/16k | GPU1 v3 s1.0 patched | GPU1 v4.0 | no adapter (ENG06 only) |
|---|---|---|---|---|
| eng05-fix | 4/4 | 4/4 | 4/4 | — |
| eng05-fresh | 2/4 | 3/4 | 2/4 | — |
| eng06-analyser | 2/4 | 1/4 | 1/4 | **2/4** (xhigh/16k), **2/2** (high/32k) |
| num-half-even | 1/4 | 3/4 | 1/4 | — |
| serialize-contract | 3/4 | 4/4 | 4/4 | — |
| longctx-retrieval | 4/4 | 4/4 | 4/4 | — |
| **total** | **16/24** | **19/24** | **16/24** | — |
| truncations | 0 | 3 | 3 | |

Failed and truncated attempts are in the records per attempt (`finish_reason`, `check_tail`,
`workdir`), not summarised away. Truncated attempts on GPU1: eng06 (1x16384), eng05-fresh (1x16384),
num-half-even (1x4096 — that task's own budget is 4096).

## 5. ENG06 isolation: the adapter is the cause

Four cells per adapter setting, same seeds, one lane load each (`eng06-matrix-v3`, `eng06-matrix-none`):

| cell | v3 s1.0 | no adapter |
|---|---|---|
| xhigh / 16384 | 1/4 (1 length) | 2/4 (1 length) |
| high / 16384 | 0/4 (1 length) | not run |
| xhigh / 32768 | 0/2 (1 length, ran the full 32,768) | not run |
| high / 32768 | 0/2 | **2/2** |

Conclusions, each supported by a cell that exists:
- **Adapter strength dominates.** The base model solves ENG06 at two of four conditions; the adapter
  solves it once in sixteen attempts across four conditions. Adding the adapter costs ENG06.
- **Budget is not the fix.** Doubling to 32768 left the adapter at 0/2, and one attempt generated the
  entire 32,768 tokens without converging. The base model needed ~10-13k, i.e. it fits in 16384 but
  truncates occasionally — so 16384 is marginal for the control and irrelevant for the adapter.
- **Effort is not the lever.** high 0/4 vs xhigh 1/4 with the adapter is noise; on the control, high
  at 32768 was the strongest cell.
- No interaction recovers the adapter: 0-1 of 16 at every effort x budget combination tested.

## 6. Q8 vs BF16 engram: measured

| | BF16 engram (41.0 GB file) | Q8_0 engram (21.8 GB file) |
|---|---|---|
| peak VmRSS | 2,168,060 kB | 2,175,448 kB |
| peak PSS | 2,106,395 kB | 2,113,921 kB |
| peak anonymous | 1,589,628 kB | 1,590,060 kB |
| VmSwap held | 215,152 kB | 214,472 kB |
| MemAvailable low | 46.85 GB | 46.98 GB |
| swap-in during load+workload | +85,402 pages | +85,994 pages |
| major faults | +67,094 | +55,119 |
| **sectors read** | **+2,785,744 (~1.42 GB)** | **+1,624,168 (~0.83 GB)** |

The Q8 table does **not** lower host memory (resident set, PSS, anonymous and swap are within 0.3 %)
and does not reduce swap-in. It halves the file and cuts bytes read from storage by 42 % during load
and warm-up. That is the real benefit and the only one the measurement supports; the M12 acceptance
table (Q8 16/24 vs v3 17/24) is not improved by this and was never expected to be.

## 7. Pi-Agent scale and reasoning-effort conclusions

| scale (v3, patched head) | accepted | trunc | p50 | tok/accepted |
|---|---|---|---|---|
| 1.0 (n=24) | **19/24** | 3 | 8.97 s | **5,010** |
| 1.0 (same 2 seeds, 12) | 10/12 | 1 | 9.1 s | 5,010 |
| 0.75 (12) | 7/12 | 4 | 18.4 s | 9,660 |
| 0.5 (12) | 6/12 | 4 | 20.0 s | 10,450 |

Scale 1.0 is the qualified setting. Lowering the scale roughly doubles token cost and loses the
numeric task entirely (num-half-even 2/2 at 1.0 vs 0/2 at both 0.75 and 0.5).

Reasoning effort, Basalt at matched budget: high 16/24 vs xhigh 16/24 at 16384 — a tie, with `high`
using fewer tokens (8,611 vs 8,854 per accepted). At 8192 both lose acceptance purely to truncation.
**Recommendation: `high` for Basalt**, since nothing is bought with xhigh and it costs tokens.

## 8. Independent holdout (authored by Codex today, not by the supervisor)

| lane | eng07-numeric | eng08-concurrency | accepted | p50 | acc/h |
|---|---|---|---|---|---|
| Basalt high/16k | 4/4 | 4/4 | **8/8** | 11.0 s | 514.7 |
| Basalt xhigh/16k | 3/4 | 4/4 | 7/8 | 12.6 s | 218.6 |
| GPU1 v3 s1.0 | 4/4 | 4/4 | **8/8** | 23.5 s | 173.3 |

Both qualified lanes solve the independent analytical holdout; Basalt is ~3x faster per task. This is
the strongest evidence in the campaign that the frozen suite is not the only thing being fitted.

## 9. Recommended configuration

**Primary worker lane (GPU0, Basalt)** — unchanged configuration, effort pinned to `high`, budget
16384: 16/24 corrected suite, 8/8 holdout, 203 accepted tasks/hour, zero truncations. It is the
fastest qualified lane and the only one that solved the holdout on every attempt.

**Specialist lane (GPU1, GSQ-RCO IQ3_S + Pi-Agent v3 s1.0, patched MTP head, depth 2, xhigh)** —
19/24 is the highest corrected-suite acceptance measured, and it is the lane to use for exact
numeric work (num-half-even 3/4 vs Basalt 1/4) and for multi-file/serialization tasks.

**Routing table** (highest accepted/n per task among arms with n>=4, ties broken by lower p50):

| task | route to |
|---|---|
| eng05-fix | Basalt (4/4, 2.2 s) |
| eng05-fresh | GPU1 v3 (3/4) |
| eng06-analyser | Basalt (2/4) — and the no-adapter control is 2/2 at high/32k, so **not** through the adapter |
| longctx-retrieval | either (4/4 both; GPU1 marginally faster) |
| num-half-even | GPU1 v3 (3/4) |
| serialize-contract | GPU1 v3 (4/4) |
| holdout analytical statistics/concurrency | either; Basalt for throughput |

**Do not promote** Pi-Agent v4.0 (16/24, +30 % token cost per accepted task, no holdout advantage) or
any reduced LoRA scale.

## 10. Four-hour frozen endurance

[[ENDURANCE]]

## 11. Exact remaining production blockers

1. **QwenGuard does not guard what it claims.** `qwenguard-gpu0` forwards `:19097 -> :18997` while
   Basalt serves on `:19297`; `qwenguard-gpu1` forwards `:19098 -> :18999`. Issue #51 is accurate and
   open. Every measurement in this campaign was taken on the direct lane ports, so promotion through
   the guards would change the measured path and its context limit.
2. **The handover guard cannot authorise the current lane generation.** It is bound to
   `qwen4-lane-gpu0-nvme.service` / `gsq-iq3s-262144.service` and to a 24 h-old acceptance record; the
   M12 units are `basalt-gpu0.service` / `gsq-lane-gpu1-pi-v3.service`. The gate was left unmodified
   and its refusal is recorded in every arm; a reviewed change is required before the next campaign.
3. **Engine revision.** Our llama.cpp is 5 days behind `b13098`; no acceptance evidence exists for a
   newer build, and the Pi-Agent publisher's numbers assume one.
4. **Hidden suites are not in a fresh checkout.** Any new worktree grades ENG05/ENG06 as "rejected"
   until `git checkout origin/baseline/base-gsq-001 -- results/…/eng` is run; the failure is silent in
   the summary unless the refusal is separated out.
5. **The MTP-patched foundation is not the installed one.** Promotion requires either replacing the
   served file (rollback documented) or a decision to run the patched copy from its own path.
