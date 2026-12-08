# Prioritized experiment queue — 2026-12-07

Persistent queue for the two-GPU campaign. Reuses the V2 registry IDs; no duplicate cards.
Baseline: **BASE-GSQ-001** (`configs/baselines/BASE-GSQ-001/`). Rollback: IQ4_XS (not the
default comparator).

Ranking metric: **accepted correct engineering tasks per elapsed hour**, including load,
retry and assist time. A faster wrong model is not an improvement.

Status vocabulary: QUEUED / BLOCKED / RUNNING / TESTED / ADOPTED / REJECTED / HOLD.

## Gate that applies to everything below

`qualification.lock` is held until 2026-12-07T19:56 ET. Gate card `t_f8ab5ce7` holds wave-1
cards in `todo`. Nothing on this queue may start before the close runbook's step 4 settles
dual-GSQ admission.

## Wave 1 — first parallel arm after admission

| EXP | lane | variable | arms | control | status |
|---|---|---|---|---|---|
| EXP-02 | GPU0 | reasoning effort | **low / high / xhigh only** — see measured capabilities below | BASE-GSQ-001 at xhigh, same budget | QUEUED, corrected |
| EXP-01 | GPU1 | Pi-Agent v3.0 adapter | off vs on, original author scale | BASE-GSQ-001 adapter-free | QUEUED — revision + GDN offsets/rank/alpha/base must be verified before load |
| ENG05 | both | engineering acceptance | one card per lane, hidden 24-assertion suite | matched pair | QUEUED (`t_3a296271` A, `t_00e99f5c` B) |

Order inside wave 1: ENG05 first (it is the accuracy control for whatever the lanes are
serving at that moment and costs no restart), then EXP-02, then EXP-01 once its adapter is
verified.

## Wave 2 — after the first arm reports

| EXP | lane | variable | arms | status |
|---|---|---|---|---|
| EXP-05 | GPU0 | temperature | 0.3 / 0.6 / 0.8 / 1.0, sampler otherwise identical | QUEUED |
| EXP-04 | GPU1 | Hermes-adapted xhigh | preview vs BASE-GSQ-001 and vs best adapter-free effort | QUEUED |
| EXP-06 | GPU0 | quantization | IQ3_XXS vs IQ3_S at identical settings (already SCREENED: 14/17 both, 31/31 assertions both, 1026 MiB saving) | QUEUED — needs no re-run of the tie; only a wider unique-task set would justify repeating it |
| EXP-08 | GPU0 | engram precision | Q8 vs BF16 PLE on GSQ; paging, accuracy, latency | QUEUED |
| EXP-09 | GPU0 | MTP depth | off / 1 / 2 / 3-conditional | QUEUED — depth 3 only with more than 3 single runs per arm; the earlier "regression" claim was withdrawn |
| EXP-07 | GPU1 | adapter scaling | 0 / 0.15 / 0.35 / 0.5 / 1.0 on a promising compatible adapter only | QUEUED |
| EXP-10 | GPU1 | Pi-adapted xhigh | only if distinct from EXP-01 and compatible | QUEUED |
| EXP-11 | GPU1 | AntonDziuin adapters | only if distinct and compatible | QUEUED |

## Wave 3 — bounded, one variable at a time

| EXP | variable | note | status |
|---|---|---|---|
| EXP-16 | context productivity 65536 / 131072 / 262144 | same task mix, needle + multi-turn retrieval, max usable prompt/output reserve, VRAM/host/SSD and accepted tasks/hour; declared strata, no silent truncation | QUEUED |
| EXP-17 | batch/ubatch + cache | 2048/512 vs 1024/256 vs 4096/512, warm/cold, session isolation, TTFT/prefill; no cross-session prompt leakage | QUEUED |
| EXP-18 | host resource / PLE sharing | shared mmap inode, PSS vs RSS, RAM/swap/PSI/NVMe faults under two 256K lanes, independent restarts, protected Hindsight | QUEUED — first pass is the smoke receipt |
| EXP-19 | crossover + validation | swap GPU assignment, rerun identical controls, combine only independently demonstrated improvements | QUEUED |

## Held or closed — do not repeat without materially new evidence

| item | disposition | reason |
|---|---|---|
| EXP-03 KVLink Glue DPO v4 | HOLD | screened, accuracy-neutral, not adopted; confirmation only if a materially stronger matched experiment is justified |
| EXP-12 DFlash2 / alternative engines | HOLD | prior hard-task regression and q8_0 KV/LoRA negative evidence stand; source-only reentry until a specific correctness/compatibility fix exists |
| EXP-13 Mac IQ2_S | HOLD | missing upstream shard; do not redownload or force onto 16 GB |
| EXP-14 GDN-SAPO v3 Cycle15, Brisk | BLOCKED | provenance unverified |
| Q5 candidate, mixed Dec 7 re-release (`4177fa74`) | REJECTED | not the frozen baseline; mixed results |
| IQ3_S vs IQ3_XXS tie | TESTED | measured; not a justification to rerun as-is |
| Mac Air as peer engineering lane | REJECTED | two independent blockers, documented; Mac has no codex/claude on PATH today |

## Resource rules

- one active task per qualified profile and physical inference lane
- never load, evict or restart a model to free an occupied lane
- no duplicate weight downloads; reuse artifacts by path and verify by hash
- record actual concurrency and utilization per arm; interleave controls
- after two equivalent failed attempts: preserve evidence, change strategy

## Matched-comparison protocol (design review by Codex, 2026-12-07)

Added because the queue as first written said "same settings" without an executable schedule,
which is not a matched comparison. The governing constraint is **which changes need a server
restart** (~16 s from NVMe, cold cache afterwards) and which can vary per request.

Per request — no restart, arms can interleave inside one session:
  sampling (temperature, top_p, top_k, min_p, penalties),
  reasoning effort / reasoning budget (subject to per-request support in this binary — verify
  before relying on it; if unsupported, effort becomes a restart block),
  LoRA scale of an already-loaded adapter.

Launch-time only — one server block per value:
  engram artifact (Q8 vs BF16), KV cache type, context allocation, flash attention,
  batch/ubatch, MTP type and depth, adapter loading.

Consequences for the queue:

1. EXP-02 (effort) and EXP-05 (temperature) are interleaved inside a single baseline session,
   randomised per request, with the reference arm present in every block. They are not two
   separate lane rebuilds.
2. EXP-06 (IQ3_XXS), EXP-08 (Q8 engram), EXP-09 (MTP depth), EXP-16 (context tiers) and the
   LoRA arms each need their own server block; seven server blocks cover baseline, Q8 engram,
   three MTP settings and two context tiers.
3. Every comparison is **paired**: same prompt, same seed, same completion cap, both arms.
   Twenty paired seeds per task per candidate, ten with each GPU assignment, then crossover
   (EXP-19). Fewer than that cannot separate a real effect from sampling noise — the earlier
   IQ3_S/IQ3_XXS "tie" rested on one draw each.
4. Prefix cache is disabled for measurement runs, or held identically warm in both arms.
   A warm-cache arm against a cold-cache arm measures the cache, not the model.
5. Context tiers are only comparable on prompts that fit the smallest tier; longer retrieval
   work is a separate length stratum, declared as such.
6. Restart cost is recorded per arm and included in accepted-tasks-per-hour, not hidden.
7. Quality, truncation, latency and throughput are reported separately. No arm is ranked on
   tokens per second.
8. If a template renders two effort labels identically, that arm does not exist — use explicit
   token budgets instead of a label that does nothing.

## Measured capabilities of this build (GET /props, no generation traffic)

Both controls are per-request, confirmed from the fork's own source rather than from upstream
docs: `server-common.cpp:1654` parses `reasoning_effort` and `server-common.cpp:1685` parses
`reasoning_budget_tokens`, with the latter also declared in `server-schema.cpp:355`. So the effort
and budget arms do not need a server block.

The template also publishes which levels it accepts:

    chat_template_caps.reasoning_effort_levels    = ["low", "high", "xhigh"]
    chat_template_caps.reasoning_effort_rejected  = ["minimal", "medium", "max"]
    supports_reasoning_effort = true   supports_preserve_reasoning = true

**EXP-02 is therefore three arms, not four.** "medium" is rejected by this template. Running it
anyway would produce a data point that is either an error or a silent fallback to a default, and
in neither case an effort measurement. The same applies to any directive that lists "medium" as
an effort level — it is not available here, and that is a property of the chat template, not of
the sampler.

Still to verify at admission with real traffic (deliberately not done during the frozen
interval): that a per-request budget actually changes generated reasoning length, and that
`reasoning_effort_rejected` values are refused loudly rather than silently substituted.

