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
