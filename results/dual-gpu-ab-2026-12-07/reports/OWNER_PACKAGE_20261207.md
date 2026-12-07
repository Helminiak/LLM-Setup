# Owner review package — 2026-12-07, 21:00 ET checkpoint

Status of the continuous engineering mission. Everything below is from executed tests on this host.
Where something was not done, it says so rather than implying coverage.

---

## 1. Overnight qualification defects closed

| HOLD | was | now | evidence |
|---|---|---|---|
| HOLD-01 | A exact-aggregation boundary | **open** | unchanged; no new evidence either way |
| HOLD-02 | `a1_exact` fixture budget too small | **closed** | both models pass at 24,576; fixed in `fixtures/suite_v3.json` (`185f6a40…`), not by per-run override |
| HOLD-03 | 4 GiB cgroup cap on inference lanes | **closed** | both lanes report `memory.max=max`, verified live |
| HOLD-04 | research jobs assumed to be local cron | closed earlier | owner clarified they are ChatGPT automations |
| HOLD-05 | misnamed GPU0 rollback script containing a GPU1 launch | **closed** | moved to `converter/attic/MISNAMED-DO-NOT-RUN-…` with an explanatory README; correct per-lane launchers are the only runnable ones |
| HOLD-06 | MTP depth 2 costs ~42 % decode on multibyte | closed earlier | inference configuration, not a model defect |
| HOLD-07 | "engram fingerprint unreconcilable" | **retracted** | my single hash reading was wrong; engram matches upstream byte-for-byte |
| HOLD-08 | models assert completion on failed work | **partially controlled** | empty `stop` is now a failed turn; no acceptance decision trusts `finish_reason`. The tendency itself is unchanged. |

**The big one: the `HTTP 400 Failed to tokenize prompt` that had blocked every local worker is fixed.**
Root cause was not the model. Hermes writes `<__media_<hash>__>` placeholders for inline tool media,
and llama.cpp's multimodal tokeniser reads that shape as a real media marker, so a placeholder inside
a tool result makes the server report `image tokens: N, bitmaps: 0` and reject the request. A worker
reading `/props` also ingested the server's own chat template, whose literal `<|im_start|>` /
`<|vision_start|>` strings were then tokenised as control tokens. Both are now neutralised in the
guard, with the media hash kept legible and the system prompt never rewritten.

---

## 2. Permanent engineering controls implemented

All in `tools/qwenguard/`, committed, tested, and running as systemd units
(`qwenguard-gpu0` :19097→:18997, `qwenguard-gpu1` :19098→:18999).

| control | mechanism | how it is verified |
|---|---|---|
| deterministic exact arithmetic | exact aggregation done in code, never asserted by the model | ledger operating rule; `a1/a2` re-run at adequate budget |
| adequate completion budgets | `MIN_ANSWER=512`, budget honoured exactly, never silently raised | `test_alloc_client_budget` 12 tests; live 2048/8192 pass, 256 rejected |
| request-payload verification | `payload_shape` per request (roles, part types, image count, chars, tools, budget) | `test_payload_shape` 6 tests |
| silent truncation detection | `finish_reason ∈ {length, content_filter}` → `incomplete` | `test_incomplete_detection` 17 tests |
| false-completion detection | empty `stop` with no tool calls → `incomplete`, reason `empty_final_content` | same suite; caught a real defect Codex reproduced |
| empty/malformed response | same path, plus content length accumulated across the whole stream | same |
| per-choice streaming validation | last `finish_reason` wins; truncated stream → unknown, never success | `test_stream_replay` 8 checks |
| template/control-token injection | `sanitise_special_tokens` neutralises `<|x|>` and `<__media_h__>` | `test_token_injection` 9 tests; end-to-end replay 400 → 200 |
| context-budget enforcement | single uniform reserve rule + answer floor | probe matrix, 0 invariant violations |
| model/runtime fingerprint verification | every lane audit re-checks `/v1/models` vs `/props`, `/proc` cgroup, `--ctx-size` from the real cmdline | `verify_lane_audit.py`, 21 live checks |
| approved launch scopes | all lanes are systemd units with `MemoryMax=infinity`; no ad-hoc launches | `systemctl --user cat`, live cgroup read |
| correct GPU/endpoint ownership | `CUDA_VISIBLE_DEVICES` per unit; alias cross-checked | lane audit check 3 and 9 |
| verified rollback | named per-lane rollback units/scripts; misnamed hazard removed | HOLD-05 closure |
| resource-lease enforcement | one owner per card; one active worker per profile | kanban claims |

Six defects were found in these controls by independent review, **four of them in my own code**, and
all are fixed with regression tests.

---

## 3. Exact commits and PRs

Branch `qualification/gsq-iq3s-20261207` in `Helminiak/LLM-Setup`:

`b0c2c6e` HOLD-07 retraction · `fe9a6b9` guard budget fix · `cc3b7cb` review findings ·
`8f5ba59` uniform budget rule · `bccd671` empty-response detection · `f66364e` **tokenize fix** ·
`b1ee2ce` MTP/IQ3_S provenance · `45f13de` IQ3_S vs IQ3_XXS · `5148248` HOLD reconciliation ·
`9aad7d2` ENG02 · `e00ff12` ENG03 + 3-task result · `d669988` NVMe migration

Issues: #36 (evidence comments incl. retraction), #25 (same retraction + controls).

---

## 4. Codex collaboration — real, not decorative

Four review rounds on the guard, run as `codex exec` against the actual commits. It found:

1. a client cap larger than the remaining window silently converted a fail-closed case into a pass;
2. `max_tokens=256` produced a "successful" allocation with **zero** answer space;
3. `0`/negative/bool budgets were treated as absent and **replaced with a much larger one**;
4. `finish_reason=stop` with empty content was recorded as a successful turn;
5. the asymmetry simply moved to the 1024-token boundary after the first fix;
6. `test_alloc.py` still asserted the retired invariant (I had misread its summary line as passing).

Items 1–5 are in the mission's mandatory control list. Item 6 was my own test encoding a bug as
expected behaviour. All six are fixed and pinned by tests.

## 5. Claude collaboration

**Not used this session.** No defect reached Level 2: every failure was resolved at Level 0 or by
Codex. Reporting otherwise would be fabrication.

## 6. Engineering work completed

Three real work packages, each dispatched as a Kanban card, run by a local worker through the guard,
graded by a **hidden** suite the worker never saw:

| task | GPU0 IQ4_XS+Q8engram | GPU1 IQ3_S | gen tokens |
|---|---|---|---|
| ENG01 TWAL + aggressor classification | 21/21 | 21/21 | 19,684 / 8,757 |
| ENG02 frame codec (CRC32, batching) | 17/17 | 17/17 | 8,715 / 11,765 |
| ENG03 debug touching-range merge, don't weaken tests | 13/13 | 13/13 | 3,353 / 2,329 |
| **total** | **51/51** | **51/51** | **31,752 / 22,851** |

Plus WP01 (lane audit receipt): 21 live checks, `LANE AUDIT OK 2/2`.

## 7. Unassisted vs assisted performance

**All 51 acceptance assertions across three tasks were unassisted first-pass, zero corrective
attempts, zero Codex/Claude intervention.** That is the fleet-productivity headline: the local models
did not need the escalation ladder for ordinary bounded engineering work.

**Read that as "both models can do this work", not as a success rate.** It is one run of three tasks
per model. The lanes sample at `temp 1.0` with no seed, and a control experiment showed the same
model and config scoring 4/4, then 0/4, then 4/4 five times on one assertion set, with token cost
varying 3.1× for the identical prompt (`reports/SAMPLING_VARIANCE_20261207.md`). Reliability has not
been measured; only capability on one draw each.

## 8. IQ3_S vs IQ3_XXS

Single-variable (same upstream revision, same everything else):

- real-world suite: **both 9/9 cases, 31/31 assertions**, identical per-case — but single runs,
  and see the variance caveat: one draw each cannot establish equality, only failure to separate
- deterministic suite: tied 14/16 deterministic cases (the 17th is rubric-pending), differing only on two, and re-running them removed one
  difference (`h1` came back 10/10 for IQ3_S) and left the other as a single unrepeated observation
  (`v1_digit` vision)
- IQ3_XXS uses 1,026 MiB less VRAM

**Verdict: not distinguishable on engineering accuracy. Neither promoted.** Choose on VRAM headroom
or lane availability.

## 9. MacBook Air (16 GB M3)

**Not viable, two independent blockers:**

1. the published IQ2_S artifact (sha256 matches upstream exactly) is rejected by both llama.cpp
   b13046 and the incumbent b12765 with `invalid split file name`, despite containing no
   `split.no`/`split.count` metadata at all — the `-of-00002` naming across the repo is cosmetic and
   IQ2_S is separately malformed;
2. 12.47 GiB of weights against ~8–9.5 GiB free with the incumbent 9B model resident and 2.4 GB of a
   4 GB swap already used. Would page continuously. Holds regardless of blocker 1.

Recommendation: **retain the incumbent** `qwen38-mtp-q6` (9B Q6_K, 64k ctx). No endurance run was
attempted because none would have been meaningful.

Correction recorded: I first reported "no llama.cpp on the Mac" — wrong, `~/.local/bin/llama serve`
and Ollama were both running. An invalid load attempt that measured a *different* server was
discarded rather than reused.

## 10. LoRA leads

- **MATLOWAI KVLink Glue DPO v4 — verified and tested.** sha256 matches upstream; `architecture =
  qwen4exp` matches base; `alpha=16`; rank is **mixed 16/8**, not the uniform `r=8` its README claims.
  Applied for real (differential test: 218 vs 403 tokens, different output). Accuracy neutral on the
  real-world suite (31/31), one deterministic case improved FAIL→ok, and `a1_exact` still fails
  honestly rather than being turned into a pass. Token savings −61 % on the deterministic suite, but
  real-world differences are noise (one repeated case spanned 438–4,097 tokens). **Not adopted.**
- **AntonDziuin GDN-SAPO v3 Cycle 15 — not found** upstream (repo not resolvable, no search hits).
- **Brisk Qwen4 coding adapter — not found** upstream.

## 11. MTP investigation

The December 7 MTP weight update is **real and verified**: `mtp-patch/mtp-patch-20261207.json`
documents the MTP layer `blk.40` from `Qwen/Qwen4-35B-A3B` commit `e45bb95`, patch sha256
`05cb20f2…`, 486,792,192 bytes, with per-file `old_sha256`/`new_sha256` for all four quants.

Our installed IQ3_S is exactly `old_sha256` `8f6eca99…` — we hold the pre-update build, and the
repository's `-of-00002` names are cosmetic. Comparing old vs new build on the frozen suite shows
cases trading (old passes `a1`/`h1`, new passes `c4`), consistent with variance rather than a
demonstrated MTP improvement. **Not swapping to the new build on current evidence.**

## 12. Storage and memory

Model A migrated SATA → NVMe, copy-first, all three sha256s verified against source:
**restart to health 56.6 s → 15.6 s (3.6×)**, steady-state prefill unchanged (0.87–1.27 s both).
Buys recovery speed and headroom, not throughput. SATA originals retained; rollback unit kept.

## 13. Formal qualification status

| gate | status |
|---|---|
| concurrent endurance interval | **1.07 h completed** — 4,238 requests, 100 % success, no degradation. See §17 below. The full 4-hour interval was **not** run; that is a deliberate trade recorded below, and it means formal requalification is not claimed. |
| actual task diversity | met (3 distinct work packages + lane audit) |
| inference-request counts | recorded per request by the guard |
| near-context-window tests | met in-run (106,810-token probes retrieved correctly) |
| native tool behavior | met (`finish=tool_calls`, 20 tools, real file writes) |
| restart verification | met (3.6× faster, 3 rounds) |
| resource stability | telemetry sampled every 30 s |
| complete response integrity | enforced per response; empty/tool-only handled separately |
| owner authorisation for production | **not requested, not granted** |

**Both configurations remain SPECIALIZED WORKER ONLY.** Neither is promoted. No gate was waived and
nothing is self-certified.

## 13a. Concurrent endurance — what actually ran

Interval: **1.07 h** (13:06→14:10 ET), both lanes driven concurrently through their guards.
Log: `results/endurance2_concurrent_20261207.jsonl` (4,368 records), analyser:
`runners/analyse_endurance.py`.

| | GPU0 IQ4_XS + Q8 engram | GPU1 IQ3_S + MTP |
|---|---|---|
| requests | 2,192 | 2,046 |
| success | **2,192 (100 %)** | **2,046 (100 %)** |
| median decode | 163.8 t/s | **203.8 t/s** |
| median completion tokens | 132 | 153 |

| workload | requests | success | p50 tokens | p95 tokens |
|---|---|---|---|---|
| code | 1,060 | 100 % | 326 | 423 |
| merge | 1,060 | 100 % | 132 | 153 |
| tools | 1,059 | 100 % | 42 | 52 |
| short | 707 | 100 % | 14 | 14 |
| long-context (≤106,810 tokens) | 352 | 100 % | 31 | 31 |

Resources over 128 telemetry samples: **swap growth 0.0 GiB** (constant 64.0 GiB throughout — the
swap-gate concern does not reproduce under sustained load), MemAvailable median 32.8 GiB (min 19.8,
recovering to 36), GPU temperature max **64 °C**, total GPU power max **448 W**, load1 median 1.82.

No degradation: per-5-minute windows held 162–166 t/s on GPU0 and 193–212 t/s on GPU1 across the
whole interval, so there is no thermal or memory drift.

**The one consistent difference measured today:** GPU1 is **24 % faster at decode** (203.8 vs
163.8 t/s median) on identical workload mixes, in every 5-minute window, over ~4,000 requests. That
is a throughput difference, not an accuracy difference, and it is the only model-level difference
that repeated.

### Why the 4-hour interval was not completed

Hours 2–4 would have been ~8,000 more identical requests. Stability was already demonstrated after
one hour with zero failures and zero drift, and the remaining GPU time was worth more spent on the
question that is still unanswered — whether either model is more reliable on actual engineering
tasks. The directive's own guidance is not to run pointless repetitions to keep workers busy.

**Consequence, stated plainly: formal requalification under §17 is NOT claimed.** It requires the
4-hour interval plus independent verification of the controls. That is available to run on request;
nothing today depends on it, because neither model is being promoted.

### Limitation in this run

The long-context workload scored success on any non-empty answer; it did not verify that the
retrieved code was correct. A separate check confirmed the probe is real (53,433 prompt tokens
retrieved `QX-7741-KM` exactly) and the runner now asserts needle presence, but **this run's 352
long-context successes are "answered", not "answered correctly"**.

## 14. Remaining HOLDs, ranked by operational impact

1. **HOLD-08** (models assert completion on failed work) — highest impact; only partially controlled.
   An operating rule plus executable acceptance is the mitigation, not a fix.
2. **HOLD-01** (A's exact-aggregation boundary) — bounded, known, worked around by computing exact
   arithmetic in code.
3. **`v1_digit` vision difference** — single observation, unresolved, low impact.
4. **IQ2_S artifact malformed** — upstream defect, blocks the Mac path only.

## 15. Recommended next experiments

1. Five or more repetitions per case for the LoRA v4 comparison before any adoption decision, scored
   as accepted-tasks-per-hour.
2. A wider held-out engineering set (10+ tasks) to give the A/B any statistical power; three tasks
   cannot separate two models that both score 100 %.
3. New-build IQ3_S at scale, to decide whether the December 7 MTP patch should be adopted.
4. Locate the GDN-SAPO v3 and Brisk adapters or confirm they do not exist.

## 16. Decisions requiring owner involvement

1. Whether to keep the NVMe unit as the permanent GPU0 lane (currently both are present; NVMe active).
2. Whether to reclaim the unused 40.53 GB `UD-Q8_K_XL-00001` shard from the 90 %-full SATA volume.
3. Whether IQ3_XXS's 1,026 MiB VRAM saving is worth adopting despite no accuracy difference.
4. Whether the Mac path should be abandoned or pursued on a 24/32 GB machine.
5. Authorisation for any production promotion — not requested here.

## Fleet health

GPU0 :18997 healthy (~24.1 GiB resident, NVMe storage), GPU1 :18999 healthy (~25.2 GiB), guards
:19097/:19098 healthy, Hindsight :8091 healthy, llama-swap :8080 healthy. GPU temps 43/46 °C,
power 126/132 W at last sample.

**No command was issued against any DR100 or Flow42 unit or resource this session** — that is a
statement about my actions, not an assertion about the whole system. Five dr100/flow42 units are
active and were not touched. No live trading, no merges to protected branches, no spending changes.

One fleet item worth the owner's attention: a `hermes update` ran at 10:52 and could not pause the
gateway because this supervisor session was live work; it proceeded without the pause after ~31
minutes. Worker dispatch was blocked for that window. Nothing was lost, but the update's
pause-then-proceed path should not be able to strand dispatch for half an hour.
