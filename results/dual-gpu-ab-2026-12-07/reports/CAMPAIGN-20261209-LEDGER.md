# Campaign ledger — overnight model optimization, post-M12 (2026-12-09)

Started 08:28 UTC (03:28 EST), seven-hour window to 15:28 UTC. Owner directive transcribed to
`owner-directives/2026-12-09-overnight-model-optimization.md`, sha256 `7fef38b5cb65985d…`.
This file is appended to as the campaign runs; it is the durable record if the session dies.

## 1. Authority — and one recorded substitution

`configs/baselines/BASE-GSQ-001/handover-guard.sh check` **refuses** at the start of this campaign:

```
REFUSED: release record is not sufficient authority
  - accepted_at is 31.6 h old, beyond the 24.0 h limit
  - cannot read acceptance securely: …/POSTRUN-ACCEPTANCE-20261207T195812.json: mode 0o664
    is group/world writable
  - lane :18999 is held by an unknown process (pid 342724, cgroup …/gsq-lane-gpu1-pi-v3.service)
```

All three are true and none is a defect in the work: the guard is bound to the 2026-12-07 lane
generation (`qwen4-lane-gpu0-nvme.service`, `gsq-iq3s-262144.service`), which the M12 reconfiguration
replaced with `basalt-gpu0.service` and `gsq-lane-gpu1-pi-v3.service`; the acceptance record is from
the previous campaign's close; and the "unknown process" is our own standing GPU1 lane.

Handling: the guard is **not modified** — editing a safety gate to authorise one's own run is the
failure it exists to prevent — and no arm sets `--allow-locked`. `tools/campaign/bench_arm.py` takes
`--owner-directive`, which records the guard's verdict in every arm record and then performs all of
the guard's substantive checks itself: qualification lock absent, artifact digests verified against
the spec, port free, GPU idle. The gate must be reissued for the current lane generation before the
next campaign; that is an open item, not a waiver (see §8).

Lease constraints honoured: one experiment per GPU at a time (`HANDOVER.json`, lease transferred
2026-12-07T20:00:26-0500 to "hermes-supervisor optimisation campaign"); BASE-GSQ-001 remains the
comparison reference; rollback is `configs/baselines/BASE-GSQ-001/launch.sh`.

## 2. Live state at start (08:28 UTC)

| item | value |
|---|---|
| GPU0 | Basalt 0.7.1 NVFP4, `spec: 8`, `relaxed-drafting: 0.5`, KV int8, ctx 524288, :19297, 25,748 MiB |
| GPU1 | GSQ-RCO IQ3_S + Pi-Agent v3 LoRA s1.0, `--spec-draft-n-max 2`, ctx 262144, :18999 (QwenGuard :19098), 25,216 MiB |
| drivers | 595.112.07, CUDA 13.2 |
| host | 61 GiB RAM, 568 GB free, PSI memory avg300 0.10 |

## 3. Frontier reconciliation — verified artifacts, not timestamps

**The installed foundation does not include the Dec-7 MTP update.** ISTA's patch manifest lists
`old_sha256 8f6eca998b30c253…` for IQ3_S; our installed
`/home/joe/models/gsq-iq3/…-IQ3_S-00001-of-00002.gguf` hashes to exactly that. Hub current is
`4177fa7433d4f4d9…`, repo `lastModified 2026-12-08T09:39:40Z`, 4 quants re-uploaded.

Patch executed on a **separate copy** (`/home/joe/models/gsq-iq3-mtp-patched/`, 16.6 GB, `cp -L`),
never on the shared HF cache and never on the original:

| step | value |
|---|---|
| payload | `mtp-patch-20261207.bin` 486,792,192 B, sha256 `05cb20f2a2d2b785…` (matches manifest `patch_sha256`) |
| original before / after | `8f6eca998b30c253…` / `8f6eca998b30c253…` (unchanged) |
| patched copy | `4177fa7433d4f4d9…` = Hub `new_sha256`, 30 tensors in blk.40 replaced |

**Pi-Agent v4.0 LoRA** released 2026-12-09T07:37Z (commit `d825a04`), docs 08:03Z (`8c7bd7f`):
310 always-active tensors, r=32 α=64, 42.33M params, excludes `mtp.*`, so it inherits the Dec-7 MTP
head. Downloaded `Qwen4-35B-A3B-Pi-Agent-v4-LoRA-F16.gguf` → sha256 `2b3c5da5712bf7b3…` (matches
Hub LFS oid). Installed v3 hashes `a5f6a4c7c62042cf…` = Hub's v3 oid, so the comparison is v3 vs v4
on identical base and head. Publisher claims 53/60 vs 50/60 live Pi, and recommends
`--spec-draft-n-max 3`, `--presence-penalty 0.0`, `--reasoning-budget 3072`.

**Qwen base model**: two "Update MTP weights (1207)" commits, latest `c93e56b8` at
2026-12-08T06:25Z — after the commit the patch manifest cites (`e45bb95`, Dec 7). The patch payload
reproduces the Hub file exactly, so what we test is the current Hub artifact either way; the
manifest's provenance note is one revision behind.

**Engine**: upstream llama.cpp is at `b13098` (2026-12-09T07:31Z). Our build is
`1.1.0-dev (build 1, commit 72a780e)`, built 2026-12-04. Untested engine delta; not rebuilt — a
rebuild has no acceptance evidence of its own and would confound every arm in this window.

**Strata**: engine `strata-inkling 0.1.71` present (BUILD.json: shape inkling2, CUDA 13.0, arch
120 included); local weights are `Inkling-2-Mini-SQv2-20.strata` (19.4 GB) + vision. No "Balanced"
variant exists on this host, and both HF Strata repos hold metadata only. Screening it would take a
GPU lane away from the control configuration, so it is recorded as a candidate with its
prerequisites established and its screening deferred — the strongest genuinely new *compatible*
candidate this window is Pi-Agent v4.0, which needs no engine change.

## 4. Integrity finding: the hidden suites were absent, and one arm was thrown away

The first exp-31 run answered 24/24 requests with 0 errors, but ENG05 and ENG06 were graded by
**infrastructure refusal**:

```
REFUSED: hidden suite not pinned: results/…/eng/ENG05/hidden/test_ledger_hidden.py does not exist
```

`hidden_pin.py` fails closed by design (the test sources are deliberately not on main). Per
`eng/HIDDEN-SUITES.sha256`'s documented procedure the suites were restored from
`origin/baseline/base-gsq-001` and all 11 files verified `OK`; both graders were then smoke-tested
against their own reference solutions (ENG05 28/28, ENG06 11/11) before any arm was trusted. The
affected record is preserved at `experiments/invalid/` with a README; exp-31 was re-run in full.

## 5. Measurements

All arms: corrected suite (6 tasks x 4), hidden suites pinned, graded by the same graders. `n=24`
unless stated. Raw records: `experiments/*.json`; invalid records are in `experiments/invalid/`.

### 5.1 MTP head — patched vs installed (GPU1, v3 s1.0, n-max 2)

| arm | accepted | trunc | p50 | tok/accepted | acc/h | draft acceptance |
|---|---|---|---|---|---|---|
| exp-30 bench (old head, **no suite**) | — | — | — | — | — | 1312/2472 = **53.1 %** (warm) |
| exp-31 (patched head) | **19/24** | 3 | 8.97 s | 5,010 | 149.4 | 1,402/2,292 = **61.2 %** bench; **54,781/80,782 = 67.8 %** over the suite |
| M12 reference (old head, same adapter) | 17/24 | 3 | 11.7 s | 5,818 | — | not recorded |

Per task, exp-31: eng05-fix 4/4, eng05-fresh 3/4, eng06 1/4, num-half-even 3/4, serialize 4/4,
longctx 4/4. The head swap costs nothing in correctness and improves draft acceptance ~8 pp and
tok/accepted by 14 %, which is the mechanism the patch claims; the +2/24 acceptance is inside noise
for n=24 and is not claimed as a correctness gain.

### 5.2 Pi-Agent v4.0 (new today) — does not beat v3 on this suite

| arm | accepted | trunc | p50 | tok/accepted | acc/h | draft (suite) |
|---|---|---|---|---|---|---|
| exp-31 v3 s1.0 | **19/24** | 3 | 8.97 s | **5,010** | **149.4** | 67.8 % |
| exp-32 v4 s1.0 | 16/24 | 3 | 8.00 s | 6,488 | 119.6 | 69.4 % |

v4 loses exactly where the suite is analytical: eng05-fresh 2/4 vs 3/4, num-half-even 1/4 vs 3/4.
Equal on eng05-fix (4/4), eng06 (1/4), serialize (4/4), longctx (4/4). The publisher's gain is on
live Pi SWE repos, not on exact-integer/analyser work; on our workload it is a regression in
accepted tasks per hour at equal-to-worse correctness.

### 5.3 Basalt — effort and budget (GPU0, request-mode, n=24 each)

| arm | accepted | trunc | p50 | tok/accepted | acc/h |
|---|---|---|---|---|---|
| high / 16384 | **16/24** | 0 | 8.17 s | 8,611 | 203.3 |
| xhigh / 16384 | **16/24** | 0 | 5.73 s | 8,854 | 188.2 |
| high / 8192 | 13/24 | 7 | 5.64 s | 7,264 | 251.1 |
| xhigh / 8192 | 15/24 | 5 | 5.65 s | 6,267 | 310.3 |

Effort high vs xhigh changes nothing in acceptance at matched budget (16/24 both); the 8192 arms
lose acceptance strictly through truncation (eng06 and eng05-fresh hit the cap), so 16384 is the
right budget and the higher acc/h at 8192 is bought with truncated answers, not speed.

Per task, high/16384: eng05-fix 4/4, eng05-fresh 2/4, eng06 2/4, num-half-even 1/4,
serialize 3/4, longctx 4/4. Basalt is the fastest qualified lane measured tonight (203 acc/h vs
149 on GPU1) and is the only config that solved the independent holdout tasks on the first attempt
(see 5.5).

### 5.4 Independent holdout tasks (authored today by Codex, not by the supervisor)

`tools/campaign/suites/eng-analytic.jsonl`: eng07-numeric (exact fixed-point statistics, nearest-rank
percentiles, half-even rounding, population variance) and eng08-concurrency (linearization and
idempotency defects in a concurrent aggregator). Graders carry 50 and 35 assertions plus 9 negative
controls each; the self-test (`checks/selftest/run_eng_analytic.py`) proves reference PASS and wrong
solution FAIL, including spoofing, multiple-block, syntax-error and hang cases: 25 invocations.

Basalt, holdout: see `basalt-holdout-*` records.

### 5.5 Backlog items found while running

1. **Grader availability is not guaranteed by a checkout.** A fresh worktree has no hidden suites;
   every ENG05/ENG06 attempt silently became "rejected" until restored. The refusal is correct, but
   nothing in the arm summary distinguished "grader refused" from "model failed" — `report.py` now
   does, and any future arm must fail loudly instead.
2. **Guard digest drift.** `eng07_numeric_grade.py` changed after its digest was recorded; the
   harness refused the arm (`does not match its recorded digest`). Correct behaviour, and the reason
   the holdout self-test must be re-run after any grader edit.
3. **QwenGuard placement.** `qwenguard-gpu1.service` forwards `:19098 -> :18999`, so the lane used
   for every arm is also the production write path when a worker is dispatched; nothing used it in
   this window (`dispatch-tick.log` ready=0 throughout, no ESTABLISHED sockets). `qwenguard-gpu0`
   forwards `:19097 -> :18997`, which is not the Basalt port (`:19297`) — issue #51 is accurate and
   still open, and any promotion through the guard would be wrong for GPU0.


## 6. Interval close (13:47–13:53 UTC)

**Endurance ACCEPTED.** 4.00 h declared, 4.016 h observed, both lanes under continuous load, 59 graded
attempts at 0.983 coverage, 42 accepted, 0 transport failures, 0 restarts, 0 dead workers, throughput
flat. Frozen manifest and both specs hashed at freeze; the qualification lease kept every dispatcher
tick out of the lanes for the whole interval.

**Post-run acceptance ACCEPTED** (`results/POSTRUN-ACCEPTANCE-20261209T085059.json`): artifacts
re-hashed (patched foundation `4177fa74…`, engram, mmproj, engine all `ok`), `:19297` SERVING,
`:18999` RELEASED. The first attempt is INCOMPLETE and kept under `results/superseded/` — the tool
measured the interval end from the last graded request, which runs every 8 minutes, so a complete
interval looked short. Fixed and re-run.

**Environment restored to as-found:** `gsq-lane-gpu1-pi-v3.service` restarted (v3 on the *unpatched*
file, the unit file unchanged, 24,934 MiB on GPU1), Basalt untouched at 25,644 MiB on GPU0. The patched
copy stays on disk as a separate artifact; nothing in the serving path was modified.

**Qualification lease removed** after acceptance so scheduled work is not blocked indefinitely: the
lease's purpose was to keep dispatchers off the lanes during the interval, and the interval is over.

## 7. Productive engineering delivered alongside the qualification

- **PR #68**: the authority gate binds to data (`configs/baselines/ACTIVE` + that baseline's
  `lanes.json`) instead of a hardcoded directory and unit tuple, so the M12 rename no longer makes it
  refuse for the wrong reason. Two defects found by independent review of the first version are fixed
  (binding outside the acknowledged evidence; port→unit mapping by tuple position), plus a third the
  second review found on the acknowledgement path. The release path had no test coverage at all; it now
  has 12 cases, and the binding has 9. 48 tests pass. `BASE-GSQ-002` carries tonight's qualified
  configuration as a **proposal**, deliberately not activated.
- **PR #69**: this evidence, the harness, the independent holdout suite and book section N.
- **Issue #36** carries the receipt and the recommendation.

## 8. Honest statement of what was not done

- **Engine revision** (upstream `b13098`) not built or tested: a new engine has no acceptance evidence
  of its own and would have confounded every arm in a single seven-hour window.
- **Strata/Inkling** not screened: prerequisites established (engine `0.1.71`, arch 120, 19.4 GB local
  weights, no "Balanced" variant) but screening needs a GPU lane, and both were committed.
- **Depth 3** measured bench-only (author's recommendation): decode 208.8 t/s, draft acceptance 52.5 %
  — no reason to leave depth 2, so no full arm was spent.
- **MacBook Air MLX candidates** blocked by the host's Python 3.9 (exact requirement recorded in
  `CAMPAIGN-20261209-RESULTS.md` §9a); no weights were downloaded.
- **v4.0 equivalence** is not proven: n=24 gives 6 v3-only vs 3 v4-only (exact McNemar p≈0.51). The
  claim is "no gain demonstrated at higher token cost", not "v4 is worse in general".

## 9. Post-campaign convergence (afternoon, 2026-12-09)

Work done after the interval closed, with the receipts it produced.

**QwenGuard (#51) — the guard was enforcing nothing on GPU0.** `qwenguard-gpu0` forwards to `:19297`
correctly (the `:18997` in the issue is stale), but its prompt counter
`POST /v1/chat/completions/input_tokens` 404s on Basalt, so every request took
`passthrough_no_count`: no context check, no budget sizing, no error. Fixed in PR #70 by counting via
`/tokenize` with calibrated template overheads and recording `count_method`. Verified live: action
clamp, ctx 524288, `max_tokens=16384` preserved, and the same 10,818-token eng06 completion as the
direct port. **Guarded vs direct, measured on the long analytical task (temperature 0, max_tokens 16384):**

| lane | direct | guarded | finish |
|---|---|---|---|
| GPU0 Basalt, eng06-analyser | 10,818 completion | 10,818 | stop |
| GPU1 IQ3_S, eng06-analyser | 10,705 completion | 10,705 | stop |

Identical on both lanes. The guard injects `reasoning_budget_tokens=8192`, and both lanes produced
completions well beyond that (10,818 / 10,705), so the injected budget is advisory on these engines and
does not cap reasoning — the artificial 2048/1024 limits have not returned through the guarded path.

**Production profiles now use the guards** (`basalt-worker-gpu0` → `:19097`,
`q35-worker-gpu1` → `:19098`); guarded and direct were compared on both lanes before the change.

**Host memory — churn, not a leak, not the engram.** Two servers hold 42.5 GB of swapped *anonymous*
memory (Basalt 32.0 GB, hindsight-extract 10.5 GB); the engram is file-backed (`Pss_File` 70 MB).
100 s of Basalt load faulted 2.2 GB of its own anon back in with zero new swap-out. The single OOM
kill was a Hermes worker scope hashing artifacts under a cgroup limit. Record: `reports/HOST-MEMORY-20261209.md`.

**Hindsight retention — a missing model, not a timeout.** The retain route asked Ollama for
`qwen3.5:4b`, which did not exist (404 in 0.23 s) so every retain fell through to the CPU server.
Pulled the model, then found the 4B emits reasoning and returns empty content unless
`reasoning_effort=none` (measured: 300 tokens/empty vs 17 tokens/valid JSON/1.24 s); recorded in
`local-backend.env`. The effective retain provider (mini-pc `bonsai25-27b-pascal`, 60 s timeout) answers
a three-fact extraction in **3.2 s at 21.7 tok/s**, so a 180 s timeout is not indicated and the
256-token "limit" was a probe artifact (`RETAIN_MAX_COMPLETION_TOKENS=4000`).

**Harness — a refused grading is infrastructure.** `runner.grade()` now separates accepted / rejected /
infra_invalid / unchecked, and `provision_hidden.py` makes the hidden suites reproducible by pinning 11
digests and restoring bytes from `origin/baseline/base-gsq-001`. First version was rejected by Codex
with four reproduced defects (grader refusal still scored as rejection, hanging candidate classified as
infrastructure, path escapes, self-certifying pin file); all four fixed and re-tested, second review
pending. Not merged until approved.

**Authority gate.** Third Codex pass at `60bffdc`: **APPROVE as a proposal**, HIGH-1 closed, "does not
weaken the gate", activation not approved. The 002 admission package (`ADMISSION-PACKAGE.md`) now
carries today's re-verified fingerprints, the negative-test matrix, and the restart-persistence test
actually run (identical argv and n_ctx after a unit bounce).

**Frontier.** Upstream llama.cpp `b13098` = `7b9a6d7` (2026-12-08, CUDA fusion overlap checks); our
engine is upstream lineage at `72a780e` (2026-12-04), so a rebase is a real but unqualified delta.
ISTA's GSQ-RCO repo is unchanged since 2026-12-08 (patch files present, no new head). New same-day
candidate: `Yanyun233/Qwen4-35B-A3B-Pi-Agent-v3-Mixed-GGUF` (16.29 GB IQ3), a fused v3 **without the
PLE/engram table** — relevant to the memory problem as well as to acceptance.

## 10. Fleet qualification results (afternoon)

**MacBook Air — qualified as an engineering worker, with two non-obvious requirements.** Python 3.12.16
(python-build-standalone) + mlx 0.32.5 / mlx_lm 0.32.2 was the whole blocker: `qwen3_5` exists in that
release, and the 3.9 ceiling could not install it.

| run | flags | result |
|---|---|---|
| first | none, 120 tok | 19.3 tok/s, 5.30 GB, 0 swap |
| 400 tok | none | **Metal "Insufficient Memory"**, 117 s, no output |
| 700 tok | none | 2,188 chars of reasoning, **no code** |
| 2,500 tok | none | still **no fenced block at all** — a bigger budget does not rescue the default configuration |
| 400 tok | `--max-kv-size 4096 --chat-template-config '{"enable_thinking": false}'` | **one fenced block, 5/5 semantic cases, 18.9 s, 5.66 GB, 0 swap** |

The model is a thinking model that allocates an unbounded KV cache by default on a 16 GB machine; both
failures are configuration, not capability. With those two flags it answers correctly and cheaply.

**MINI-PC / Hindsight — the retention bottleneck was a missing model, not a timeout.** Detail in §9.

**Production worker call through the guarded lane — exercised.** Kanban card `t_3fe37f5c`
(`basalt-worker-gpu0`) was dispatched, crashed once, and completed in 23 s on the second run. The first
run exposed two real defects, both fixed: the guard asked for the entire remaining window as
`max_tokens` (511,251) so Basalt refused every request, and when the engine restarted `/props` reported
no window and the guard answered 413 to everything. Guard records for the completed run show
`max_tokens=65,536` and a 20,253-token prompt.

## 11. Two campaign selftests are red, and one of them was testing the wrong tree

Scoped after #72 merged, because "the harness is verified" is not true while they are red.

**`selftest_pipeline.py` hardcoded the deployed checkout** (`RUNNER = /home/joe/LLM-Setup/tools/...`).
Every run therefore graded the *deployed* runner — commit `262f7eb`, whose `first_pass_rate` is
`len(acc)/len(done)` — while the code under test sat in whichever worktree launched it. That is why the
same two assertions failed in both worktrees and why it went unnoticed: the test could not see the code
it was supposed to judge.

Pointing it at its own checkout (`CAMPAIGN_ROOT` overridable) is correct and is the change to make, but it
exposes a second problem: with the suites provisioned in a linked worktree, the stub run still yields
zero accepted ENG05 attempts, so six assertions fail rather than two. Either the stub's canned answer no
longer satisfies the ENG05 grader or the stub's workdir handling differs from the deployed tree's. That
diagnosis is unfinished — the edit was reverted rather than committed half-understood.

**`selftest_lifecycle.py` depends on scratch state.** It chmods
`~/.hermes/profiles/hermes-supervisor/cache/scratch/fake_llama.py`, which the scratch pruner removed. A
test whose fixture lives in a pruned cache is not a test; the fixture belongs vendored under
`tools/campaign/` with the other stub servers.

Both reproduce identically on the unmodified campaign branch, so neither was caused by the harness work
that just merged.

## 12. Production convergence: memory bounded, guard corrected, harness closed (evening)

Owner directive of 2026-12-09 (production convergence, memory stabilization, fleet commissioning).

### 12.1 Basalt memory is not KV cache, and the difference matters

Three configurations, same model, same effort/budget/sampling, each after a clean engine start and one
1,645-token / 10,818-token request:

| # | max-context | conv cache | checkpoint pool | RSS | Anonymous | Swap |
|---|---|---|---|---|---|---|
| A | 524,288 (5.5 h uptime) | 8192 MiB / 8 | 4096 MiB | 12.75 GB | 10.70 GB | 0 |
| B | 131,072 | 8192 MiB / 8 | 4096 MiB | 12.61 GB | 10.54 GB | 0 |
| C | 131,072 | 2048 MiB / 4 | 1024 MiB | 9.50 GB | 7.44 GB | 0 |

A 4x context cut moved RSS by 1 %. The checkpoint pool is a hard reservation (its mapping is exactly
4,194,304 kB, and cutting it 4096→1024 MiB removed 3.11 GB); the conversation cache is lazy (8 GiB→2 GiB
changed nothing at startup). `prompt-cache` 24→4 likewise changed nothing at startup, so Claude's
top-suspect "uncapped consumer" cannot be confirmed or rejected without a slope measurement over hours.

Claude rejected `MemorySwapMax=0` as a first move (it converts page-in into OOM and does not bound the
consumer). Adopted from that challenge: `MemoryHigh=18G` as a soft throttle under the swap ban. Envelope
is now 18 GiB soft / 48 GiB hard / 0 swap against a measured 12.6 GB resident. Rejected: permanent cache
cuts on startup evidence alone. Root cause is **bounded and instrumented**, not fixed — the anon slope
test is the open item.

### 12.2 Engine restarts are not service restarts

Four engine stalls, 12-08 15:49, 18:54, 21:19 and 12-09 10:33, all `no progress for 60 s`; systemd
`NRestarts=0` throughout. Stages: `request -1` x3, `batch window -1` x1, `reading the prompt, from token
171058` x1. Two mechanisms: page-in of 32 GB swapped anon (the 10:33 event, 2.12 M major faults), and
`--ple-io direct` uncached PLE reads on a 171k-token prompt. No stall occurred after 10:33 across every
restart, both memory configurations and both load runs.

### 12.3 Swap isolation qualified

`MemorySwapMax=0` on `basalt-gpu0` via drop-in, host swap and oomd untouched. 240 s, three concurrent
workers through `:19097`: 27 requests, 0 errors, 0 stalls, peak RSS 10.46 GB, `VmSwap` 0 in every
sample, swap-out 0 MB, memory PSI 0.00. Qualified for the measured configuration; the 12 h slope is not
yet qualified.

### 12.4 QwenGuard: three defects closed, all measured on the lane

1. The estimator ignored `tool_calls`. Measured before/after on the live engine: plain chat 34 actual
   (old exact, new +8.8 %), tool-heavy 546 actual (old **−23.6 %**, new −3.7 %), 2.5k JSON 2,573 actual
   (old exact, new +10.0 %). The 19,556-vs-14,381 worker payload is the same defect at scale.
2. The margin is no longer a blunt 1.20 over an accurate count (1.10 plus real tool framing), so the
   window is not needlessly narrowed.
3. Unknown context no longer forwards blind: `(engine pid, n_ctx)` cached, `/props` retried with
   backoff, cache used only when the engine **generation** is unchanged, otherwise 503
   `lane_unavailable`. Plus a caller asking for 16 tokens is no longer 413'd by the 256-token reasoning
   floor (`clamp_client_small`, reasoning explicitly off).

Commits `9c8d154`, `b9b7c9c` on `fix/qwenguard-basalt-count`; 279 tests pass.

### 12.5 Harness: P0-D closed

Codex found the cause of the zero-acceptance PR #72 left open: the local runner consumed the deployed
suite, whose check commands named graders under `/home/joe/LLM-Setup`; canonical verification refused
those external paths and all six stub attempts became `infra_invalid` with `accepted=null` — never model
rejections. Both canned ENG05 responses contain the reference implementation and grade 28/28.

PR #74 at `3ba2d68`, verified three ways with hidden suites provisioned 11/11 — linked worktree,
different working directory, and a fresh clone of origin (5 files written from
`origin/baseline/base-gsq-001`): grading, checks, pipeline, concurrency and lifecycle all PASS. Codex
could not run them inside its sandbox (EPERM on sockets, session bus denied), which is why the live runs
are recorded here rather than in its report.

### 12.6 Live configuration at this checkpoint

- GPU0 Basalt: max-context 131072, kv int8, spec 8, ple-io direct, prompt-cache 24,
  conversation-cache 8192/8, checkpoint-pool 4096, `MemorySwapMax=0`, `MemoryHigh=18G`,
  RSS 12.60 GB, swap 0, guard `:19097`.
- GPU1 IQ3_S + Pi-Agent v3 (unpatched foundation): guard `:19098`.
- `ACTIVE` remains BASE-GSQ-001. BASE-GSQ-002 remains a proposal.

## 13. Guard 413s void the first production window; second window open

The first production window ran 16:24:35-16:26:59 UTC (manifest 70669528) and was voided after 2m24s: 71 HTTP 413s, split across both
lanes, from the guard refusing the probe (`max_tokens 256`) and the load worker (`max_tokens 192`) although
ctx was 131072/262144 against a 52-token prompt. Two refusal shapes exist — `insufficient context` and
`no answer space` — and the earlier small-budget fix matched only the first. The decision now happens
before `allocate`, so it cannot depend on which message the allocator returns; verified on both
production guards at 192, 256 and 16384. Invalid journal kept in
`endurance-production/superseded/` with a README; the interval is void rather than partial.

Second window opened 16:27:54 UTC against manifest `PRODUCTION-QUALIFICATION-MANIFEST-20261209T1630.json`
(with the guard sha256 recorded), `:19097` / `:19098`, GPU0 at 131072 with `MemorySwapMax=0` and
`MemoryHigh=18G`. At 0.06 h: 0 errors, 0 dead lanes, 0 pid changes, both lanes graded 1/1 accepted; the last engine stall in the log remains 12-09 10:33, so nothing has stalled since the context/swap change.

### PR #74 merged, with the exception stated rather than implied

Codex APPROVED `3ba2d68` on the committed blobs and merged as `a2b103d`. Its caveat: `build_suite` still
emits deployment/scratch paths, and `build_specs`, `autodispatch`, `release_record`,
`postrun_acceptance`, the resource scripts and the real-03/04/eng suites keep absolute references. So the
five applicable selftests pass in three environments and the harness is **not** claimed portable end to
end. Issue #75 records exactly that gap. This is the documented exception the directive allows, not a
general claim of verification.

## 14. The endurance window is qualifying BASE-GSQ-001, not BASE-GSQ-002

Checked at the process, not at the manifest. The running GPU1 engine (pid 1810394, the lane behind
`:19098`) loads:

    -m /home/joe/models/gsq-iq3/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf
    --lora /home/joe/models/loras/qwen4-pi-agent-v3-lora-f16.gguf

That is the **unpatched** foundation. BASE-GSQ-002 `argv` instead points at
`/home/joe/models/gsq-iq3-mtp-patched/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf` (MTP head
4177fa74) on port 18999. So this interval qualifies the configuration the owner calls the unpatched
specialist, and **it cannot be used to admit BASE-GSQ-002**.

Two further state facts, verified: `configs/baselines/ACTIVE` still reads `BASE-GSQ-001`, and
BASE-GSQ-002's manifest declares `manifest_version 0.1.0-proposed` with
`"production_acceptance": "NOT GRANTED"`.

Admission therefore needs, in order: a window that actually runs the patched head through the guarded
paths, its acceptance, a fresh release record, and the protected owner acknowledgement.

## 15. Hindsight failover: the one real defect, patched and accepted in isolation

Claude's decision table over the seven cancellation cases found exactly one gap, and I reproduced it as a
test before touching the package:

- **Pre-patch**, a cancellation already requested on the task but surfaced by the member as an ordinary
  `Exception` (closed client, or a deadline racing the cancel) made `_dispatch` start the next member's
  call - up to 900 s for retain - under a task nobody was waiting for, and cool the healthy primary on the
  way out. The test failed with the fallback having been called once.
- **Post-patch**, the same test passes: the task settles as `CancelledError` and the fallback is never
  called. 9/9 tests pass, including genuine cancellation, transport failure, provider timeout,
  `OutputTooLongError`, both-failing (last error surfaces, exactly one call per member) and a single-member
  chain.

`_should_failover` is untouched: it is correct, and the symptom was never in it.

Implementation: `tools/campaign/patch_hindsight_failover.py` - three anchored edits (import asyncio;
capture `task.cancelling()` and convert to `CancelledError` when it has increased; log the exception class
instead of an empty `%s`), idempotent, with a backup, a JSON receipt holding before/after SHA-256, and a
`--revert` that refuses to run if the file changed underneath it. Applied f9038239 -> b5cad8b6.

**Not active.** The running service still has the old module in memory; activation is a restart, which is
an authorized safe boundary and not inside this endurance window. The change only removes fallback work
under cancellation, so an unexpected restart would not alter the endurance workload either.

Also corrected from the same review: 44 "LLM member 0" lines are 32 failures + **12 recoveries**, not the
3 I reported from a tail.

## 16. Issue #75 closed in code (PR #76), and the pass found stale rollback bindings

Codex implemented the portability pass (`f44f222`) but its sandbox denied socket creation and the systemd
user bus, so it could only report the socket tests as PARTIAL. Run here instead:

    provision_hidden.py  11/11 verified; 5 written from origin/baseline/base-gsq-001
    grading, checks, pipeline, concurrency, lifecycle, portability   all PASS
    validate_eng_core.py --require-hidden                            20 checks, 0 failed
    grep '/home/joe/LLM-Setup' and 'cache/scratch' in tools/campaign/  no matches
    build_specs.py regeneration                                       0 /home/joe paths

The load-bearing finding is not the portability itself but what regenerating surfaced: every one of the 24
arms carried `rollback.manifest_sha256 = 7360c812…`, while `configs/baselines/BASE-GSQ-001/manifest.json`
has hashed `2da94260…` since `55d05e9` changed it. Every arm's rollback record therefore named a manifest
that no longer exists. Regeneration changed exactly that line per file and nothing else - which also shows
the builder is deterministic - and the regenerated specs are committed with the verification.

Independent exact-SHA review of `47822ad` is running. The separate effort from the same batch is #76's
predecessor work: 51 files, six builders/resources plus the real-0x suites, canonical grader verification
untouched.

## 17. Window 2, per-task acceptance at 1.8 h (interim, not the verdict)

    gpu0-basalt 10/14          gpu1 8/13
      eng05-fix         3/3      eng05-fix         3/3
      eng05-fresh       1/3      eng05-fresh       1/2
      eng06-analyser    2/2      eng06-analyser    0/2
      longctx-retrieval 2/2      longctx-retrieval 2/2
      num-half-even     0/2      num-half-even     0/2
      serialize-contract 2/2     serialize-contract 2/2

Two of these reproduce overnight findings independently rather than restating them:

- **num-half-even is 0/4 across BOTH lanes**, the same task that scored 3/4 in one arm and 0/5 in another
  under a frozen configuration overnight. That strengthens the §N9 conclusion that this task's grade is
  not a stable discriminator, and it is now the single largest contributor to the acceptance gap.
- **ENG06 is 2/2 on Basalt and 0/2 on GPU1**, which is the overnight Pi-Agent v3 weakness showing up again
  in a different window, with a different load pattern.

All nine rejections report `finish=stop` with no transport error and no grader error, so they are genuine
model answers the grader refused - the infra_invalid separation is doing its job rather than inflating the
denominator.

## 18. Guard telemetry inside window 2 — and a real gap it exposes

Computed from `/home/joe/.local/state/qwenguard/metrics-gpu{0,1}.jsonl` since the window start:

    gpu0  actions: clamp_client_small 1920, clamp 14   count_failed 0   max_tokens 16384/16384
          count_method: "tokenize_approx (input_tokens failed: HTTP Error 404: Not Found)"  x1934
    gpu1  actions: clamp_client_small 1608, clamp 13   count_failed 0   max_tokens 16384/16384
          count_method: "input_tokens"  x1621

Three things this establishes, and one it exposes:

- **No rejections and no count failures** across ~3,550 requests, so the small-budget 413 defect stays
  fixed under sustained load, and no request fell through the `passthrough_no_count` path.
- **Requested budgets are preserved**: every graded request carried 16384 in, 16384 out of allocation. The
  65536 ceiling did not silently replace the qualified budget.
- **The Basalt engine has no `/input_tokens`**: every GPU0 request is counted approximately, while GPU1's
  llama.cpp lane counts exactly. So the estimator fix from this session (tool_calls, tool framing, 1.10
  margin) is not a nicety on GPU0 - it is the only protection that lane has, and the window's zero
  rejections are the evidence that it holds at this prompt size. It is still approximate, and a
  context-boundary test on GPU0 should be run deliberately rather than inferred from load traffic.

## 19. Exact counting is available on both engines — queued, not applied

The telemetry above says GPU0 counts approximately because `/input_tokens` 404s on Basalt. Probing the two
engines directly (one request each, read-only):

    19297 (Basalt)   POST /apply-template -> 200   POST /tokenize -> 200
    18999 (llama.cpp) POST /apply-template -> 200   POST /tokenize -> 200

and the applied template already contains the engine's own preamble:

    {"prompt": "<|im_start|>system\nReasoning effort is set to high.<|im_end|>\n<|im_start|>us…

So an exact count is two calls, on both lanes: `/apply-template(messages, tools)` for the serialised
prompt as the engine will actually build it, then `/tokenize` on that string. That removes the estimator
entirely - including the 23.6 % tool-heavy error this session measured - and it covers template expansion,
the reasoning-effort preamble and tool schemas by construction rather than by margin.

**Not applied.** The directive freezes the guard implementation for the endurance interval, and this is a
change to the request path. It is queued for the first authorized window after 20:27 UTC, with the margin
kept as a fallback when either call fails (a 5xx or timeout must degrade to the current estimate and say
so in the metric, never to a blind forward).

## 20. #75 closed by #76 (9b93243) — two review rounds, both findings real

Codex's first verdict on 47822ad was REQUEST CHANGES, and both findings were verifiable claims about my own
work rather than style:

1. `basalt_arm.py` resolved its own root and defaulted to a literal `/tmp`, so `CAMPAIGN_RUNS` and `TMPDIR`
   were ignored. The verification note's phrase "every builder/runner/resource path" was therefore false.
   Fixed to `paths.RUNS`, and `test_portability_locations.py` pins it: 5/5 on the fixed tree, **2 failures
   against 47822ad**, reproduced independently by Codex.
2. Only the 24 builder-owned specs had been regenerated. The nine hand-maintained `exp-30`..`exp-38` specs
   still carried `7360c812…` - a rollback binding to a manifest that has hashed `2da94260…` since 55d05e9.
   All 33 specs now match; each of the nine differs from its previous version only in that hash.

Second verdict: **APPROVE at 95145e9**, merged as `9b93243`. Codex confirmed grader integrity was untouched
(canonical graders, digest and hidden-suite authentication, grading/refusal paths all unchanged from the
pre-PR baseline; infrastructure failures remain distinct from candidate rejection), and that f44f222
survives apart from the specs.

Verified at the merged SHA: six selftests PASS, validate_eng_core 20/20, hidden suites 11/11,
test_portability_locations 5/5. Issue #75 closed with that evidence.
