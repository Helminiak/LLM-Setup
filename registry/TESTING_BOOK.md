# Canonical LLM engineering testing book

One maintained record of every model, adapter, engram, engine and configuration we have put in
front of real engineering work, what it actually did, and whether it is deployed.

This book **extends** the existing registry system rather than replacing it:

| record | scope |
|---|---|
| `registry/qwen4-capabilities.json` | per-candidate capability/lifecycle state, consumed by dispatch |
| `registry/qwen4-lora-intelligence.jsonl` | daily adapter-intelligence deltas (branch `research/qwen4-lora-intelligence`) |
| `results/dual-gpu-ab-2026-12-07/EXPERIMENT_REGISTRY_20261207.md` | campaign-scoped candidate dispositions and hold register |
| `results/dual-gpu-ab-2026-12-07/reports/ENGINEERING_LEDGER_20261207.md` | engineering acceptance ledger (ENG/WP/REAL tasks) |
| **`registry/TESTING_BOOK.md` + `registry/testing-book.jsonl`** | **the consolidated index over all of the above** |

`registry/testing-book.jsonl` is generated, not typed:

    python3 tools/registry/build_testing_book.py \
        --experiments results/dual-gpu-ab-2026-12-07/experiments \
        --out registry/testing-book.jsonl

Every row carries `record_sha256`, so a book row can be tied to the arm record it came from, and
every field the evidence does not carry is listed in `unrecorded` rather than guessed. Two fields
carry the honesty of the row:

- `reasoning_tokens_complete` — false when at least one request in the arm has neither a measured
  count nor an estimate (30 of 33 rows are complete; `exp-01-pi-fused-s1.0` has 23/24 and is
  labelled incomplete).
- `qualifying` — true only for a complete frozen-suite run: exactly 24 rows, exactly six tasks, four
  attempts on every task, no reviewed caveat. 7 of 33 rows qualify — the n=24 arms less the
  withdrawn/duplicated baseline pair; the other 26 are recorded for their evidence but cannot rank
  a candidate.

## Status vocabulary

`RESEARCHED` `SCREENED` `DOWNLOADED` `BLOCKED` `TESTED` `REJECTED` `CANDIDATE` `QUALIFIED`
`DEPLOYED` `OPERATIONALLY VERIFIED` `SUPERSEDED`

**`DEPLOYED` is not `OPERATIONALLY VERIFIED`.** A merged configuration is not a deployed one, and a
deployed one is not verified until it has served real accepted work at a stated revision. Nothing in
this book is `QUALIFIED` unless it passed the frozen acceptance suite at an exact SHA; publisher
benchmarks and research recommendations are never local qualification.

---

## A. Disposition table

| candidate | revision / artifact | status | evidence | deployed |
|---|---|---|---|---|
| GSQ-RCO IQ3_S (BASE-GSQ-001) | model `8f6eca998b30c253`, engine `72a780e6a6` | OPERATIONALLY VERIFIED | ENG/REAL ledger, 4 h endurance, live lane `:18999` | yes (GPU1) |
| Pi-Agent v3.0 LoRA | `jamesarslan/…Pi-Agent-LoRA` `Qwen4-35B-A3B-Pi-Agent-v3-LoRA-F16.gguf`, sha256 `a5f6a4c7c62042cfcba678906e702c0d92411fe4db50f923fc1c94a2500b7117`, 108,416,896 B, alpha 64, ranks {64:60, 32:190} | CANDIDATE | 14/24, 99.02 acc/h, −36 % reasoning; REAL-01 −50 % reasoning | no |
| Pi-Hermes concise, fused conversion | `loras/converted/qwen4-pi-hermes-concise-fused-qkvgate.gguf`, 100,302,304 B, 440 tensors, 220/220 targets, residual 0 | CANDIDATE | s0.5 15/24 @ 87.74; s1.0 12/24 @ 99.97 | no |
| KVLink Glue DPO v4 | `loras/kvlink_glue_dpo_v4_nomoe.gguf`, 212/212 targets | TESTED | 14/24 @ 63.74 acc/h | no |
| Engram Q8_0 | `ngram/…-ngram-Q8_0.gguf` sha `537fac733dd30320`, 21,760,487,616 B | TESTED | 13/24 @ 77.78; ~zero VRAM delta | no |
| Reasoning effort low | BASE-GSQ-001, `reason=low` | TESTED | 9/24 @ 135.53 | no |
| Reasoning effort high | BASE-GSQ-001, `reason=high` | TESTED | 11/24 @ 78.83 | no |
| Reasoning effort xhigh | BASE-GSQ-001, `reason=xhigh` | DEPLOYED | 12/24 @ 73.76/72.88 | yes (GPU1 lane argv) |
| Basalt 0.7.1 + Qwen4 NVFP4 | `basalt-v0.7.1-linux-x64`, `Qwen4-35B-A3B-NVFP4.basalt` | CANDIDATE | challenger; lossy flags on | yes (GPU0, as challenger) |
| NInfer | `qwen4_35b_a3b.ninfer` sha `7bc003cc38e087cd`, 34,205,684,228 B | BLOCKED | build deps; storage admission | no |
| Strata | v0.2.28 (no 0.1.75.1 exists) | SCREENED | format compatibility unverified | no |
| llama.cpp b13056 / `d7e1e79` | isolated build only | DOWNLOADED | frozen production binary untouched | no |
| EXL3 2.67 bpw | Mia-AiLab | RESEARCHED | different runtime, tool-calling unverified | no |
| Looped Qwen4 | `sliderforthewin` | RESEARCHED | no GGUF; needs conversion | no |
| Mubit sparse engram | NGram-Memory-512 | DEFERRED | full model, would replace baseline | no |
| dymoo Pi-Hermes LoRA (raw) | fails tensor compatibility on fused quant | REJECTED | PR #41 screen | no |

### A2. Daily LoRA intelligence, incorporated (PR #39 registry, 2026-12-08 revision)

The daily registry lives on branch `research/qwen4-lora-intelligence` (PR #39, still open), read at
exact commit `a96864e3ea0b2b60c5e8d4e142da72fca3142062` (2026-12-08T08:34-05:00, "Record Dec 8 LoRA
inventory coverage and limitations"): `registry/qwen4-lora-intelligence.jsonl` (86 entries) plus
`registry/qwen4-lora-intelligence-coverage.json`. Every figure in this subsection is from that commit;
the previous commit on the branch carries 58 entries and scores Pi-Agent 67/`REQUALIFICATION_BLOCKED`,
so the commit must be cited or the numbers are not reproducible. Its own coverage statement is the important part:

    direct_ui_reported 83, retained_registry 86, newly_seen 28, listing_only 71,
    api inaccessible, descendant_traversal incomplete, complete: false

So it is a **capped listing, not a complete census**, and 71 of 86 entries were never screened beyond
the listing. Status distribution: 52 `NEEDS_METADATA`, 9 `LOW_PRIORITY_POLICY_RISK`, 9
`ALTERNATE_RUNTIME_REQUIRED`, 6 `CONVERSION_CANDIDATE`, 3 `METADATA_COMPATIBLE_PENDING_TENSOR_DIFF`,
2 `LOCAL_SCREENED_NOT_QUALIFIED`, 2 `NEEDS_EVIDENCE`, 2 `SEPARATE_SPECULATION_CLASS`, 1
`REJECTED_ON_INCUMBENT_FUSED_BASE`.

Top-ranked entries and what this book does with them:

| score | entry | registry status | book disposition |
|---|---|---|---|
| 89 | `jamesarslan/…Pi-Agent-LoRA` (v3) | LOCAL_SCREENED_NOT_QUALIFIED | CANDIDATE (measured, section B) |
| 84 | `MATLOWAI/kvlink-glue-dpo-qwen4-35b-a3b` v4 | LOCAL_SCREENED_NOT_QUALIFIED | TESTED (14/24) |
| 82 | `xero0000/qwen4-brisk` | METADATA_COMPATIBLE_PENDING_TENSOR_DIFF | RESEARCHED, not downloaded |
| 77 | `AntonDziuin/…GDN-SAPO-LoRA` (v3 cycle 15) | METADATA_COMPATIBLE_PENDING_TENSOR_DIFF | RESEARCHED, artifact hash `987ec95f…` recorded, no re-test |
| 73 | `dymoo/…Pi-Hermes-Concise-LoRA` | REJECTED_ON_INCUMBENT_FUSED_BASE | REJECTED as-is; the fused conversion is the surviving form |
| 66 | `AtomicChat/…Pi-LoRA`, 64 `micic-mihajlo/…pi-lora` | CONVERSION_CANDIDATE | not adopted |

**Correction this reconciliation produces (registry defect):** the registry pins Pi-Agent to revision
`4cff14407f436e697b65262d7918591f6a84996f` and notes that "this revision differs materially from the
previously rejected artifact". Checked against the Hub this session: at `4cff1440` (2026-12-06) the
repo has **no v3 GGUF at all** — the v3 file first appears at `08c9142c` (2026-12-07T18:52Z) and is
**byte-identical at both `08c9142c` and current `main` `7a7e38a5` (2026-12-08T15:35Z)**:
`x-linked-etag a5f6a4c7c62042cf…`, 108,416,896 B, matching the local artifact exactly. Consequences:

- the tested artifact **is** the current v3 artifact — no re-download is warranted on artifact
  grounds, and the registry's revision pin must be corrected to `08c9142c` (or to the blob hash,
  which is the only stable identifier here);
- the "differs materially from the previously rejected artifact" note belongs to the *repo* moving
  between v2 and v3, not to a new v3 build;
- a genuinely new artifact appeared on 2026-12-08: `Qwen4-35B-A3B-Pi-Agent-KL-DPOP-LoRA-F16.gguf`,
  44,378,624 B, unseen by any local screen.

Also corrected by the same check: KVLink v4 is recorded in the intelligence registry with rank 8 and
alpha 16, while the campaign applied it against 212/212 resolving targets. Rank/alpha and target
count are different things; the book keeps both rather than treating one as the other.

## B. Measurement arms — frozen engineering suite, n=4 per task

Suite `tools/campaign/suites/eng-core.jsonl`, six tasks, one variable per arm, everything else
identical: model `8f6eca998b30c253`, engram BF16 `7acac59cc1bc60d7` (Q8_0 `537fac733dd30320` for
exp-08), mmproj `93d26db1c905ea7f`, engine `72a780e6a6`, ctx 262,144, KV f16, batch 2048/512,
MTP `draft-mtp` n_max 2, temp 1.0 / top_p 0.95 / top_k 20 / min_p 0.0, single GPU per arm.

| arm | accepted | acc/h | reasoning tokens | completion tokens | median wall |
|---|---|---|---|---|---|
| exp-00-baseline xhigh | 12/24 | 73.76 | 105,009 | 139,089 | 11,347 ms |
| exp-01-pi-v3 s1.0 | 14/24 | 99.02 | 67,025 | 94,917 | 10,294 ms |
| exp-01-pi-fused s0.5 | **15/24** | 87.74 | 84,759 | 117,655 | — |
| exp-01-pi-fused s1.0 | 12/24 | **99.97** | 57,256 | 81,209 | — |
| exp-08-q8engram | 13/24 | 77.78 | 104,028 | 141,151 | — |
| exp-03-kvlink s1.0 | 14/24 | 63.74 | 118,999 | 152,511 | — |
| exp-00 reason=high | 11/24 | 78.83 | 79,347 | 116,384 | — |
| exp-00 reason=low | 9/24 | 135.53 | 27,844 | 56,712 | — |

**These numbers come from the pre-correction suite and two of its six tasks were unsound** (F4):
`eng05-fresh` was 0/4 on every arm by construction, and `longctx-retrieval` graded output formatting
rather than retrieval. Arm truncation also differs materially (F6: 4/24 baseline, 2/24 Pi-Agent v3,
5/24 Q8 engram) and is counted as failure here. Treat this table as the record of what was run, not
as a ranking; the ranking requires the re-measurement in G.

Every `reasoning tokens` figure in this table is **estimated**, not measured: the arm records
carry `reasoning_tokens: null` per row and a character-count estimate instead, so the summary total
is a sum of estimates (`reasoning_tokens_source: estimated` in the jsonl; two early arms carry no
estimate at all and are recorded as unavailable). Token *counts* from the server are exact for
completion tokens; only the reasoning split is derived.

Per-task matrix (accepted / attempts), the part that aggregate scores hide:

| task | base xhigh | pi-v3 s1.0 | fused s0.5 | fused s1.0 | q8engram | kvlink s1.0 | high | low |
|---|---|---|---|---|---|---|---|---|
| eng05-fix | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| eng05-fresh | 0/4 | 0/4 | 0/4 | 0/4 | 0/4 | 0/4 | 0/4 | 0/4 |
| eng06-analyser | 2/4 | **0/4** | 2/4 | 1/4 | 2/4 | 3/4 | 1/4 | 0/4 |
| longctx-retrieval | 1/4 | 3/4 | 4/4 | 2/4 | 3/4 | 3/4 | 3/4 | 1/4 |
| num-half-even | 1/4 | 3/4 | 1/4 | 1/4 | 0/4 | 0/4 | 0/4 | 0/4 |
| serialize-contract | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 3/4 | 4/4 |

What these arms recorded (historical observations, **not** a ranking — see the caveat above):

- **Pi-Agent v3 s1.0 recorded fewer reasoning tokens for the same task set**: −36 % reasoning
  tokens, −45 % reasoning per accepted task, +34 % accepted/h. Whether that survives as an
  efficiency result depends on the re-measurement: the suite was unsound in two tasks (F4), the arm
  truncation differs (F6), and the +2/24 acceptance difference is not significant at n=4 per task.
- **`eng06-analyser` scored 0/4 for Pi-Agent v3 against 2/4 for the baseline** in these records.
  That is the largest per-task movement in the table and the reason v3 was not promoted; it is one
  observation of an adversarial task, not an established property of the adapter.
- **The fused s0.5 adapter scored 15/24 while holding the baseline's 2/4 on `eng06-analyser`.** With
  two tasks unsound and truncation unequal, that aggregate is a record of what was run, not a
  demonstrated recovery.
- **Fused s1.0 recorded 99.97 acc/h against raw v3's 99.02 at fewer accepted tasks (12 vs 14).** The
  fused-vs-raw behavioural test once proposed for this is withdrawn (F7, K2): they are different
  source adapters. What does apply is K1's byte-identical reconversion from the raw weights.
- **Reasoning effort and accepted-per-hour move in opposite directions**: accepted tasks rise with
  effort, 9 → 11 → 12, while accepted tasks per hour fall monotonically, 135.53 → 78.83 → 73.76
  (low/xhigh = 1.84×). The arms also differ in reasoning-token volume, but the records do not
  isolate the cause of the rate difference, so none is asserted here.

## C. Engineering acceptance ledger (real work, not benchmark prompts)

Both lanes behind QwenGuard, acceptance by hidden suites the workers never saw, first-pass only.

| task | skill | GPU0 IQ4_XS+Q8 | GPU1 IQ3_S | gen tokens 0/1 |
|---|---|---|---|---|
| ENG01 | spec → liquidity/aggressor | 21/21 | 21/21 | 19,684 / 8,699 |
| ENG02 | framing + CRC32 + batching | 17/17 | 17/17 | 8,715 / 11,765 |
| ENG03 | debug merge defect, don't weaken tests | 13/13 | 13/13 | 3,353 / 2,329 |
| ENG04 | exact big-integer aggregation | 21/21 | 21/21 | 3,271 / 15,603 |
| **total** | | **72/72** | **72/72** | 35,023 / 38,454 |

The ledger is internally inconsistent on ENG01/GPU1: its first table says 8,699 generation tokens
(lines 28 and 30), its later totals use 8,757. The difference is 58 tokens, and the displayed total
38,454 sums only with 8,757 — with 8,699 the rows sum to 38,396. Both totals are left as the ledger
prints them and the total is **unresolved** until the turn record decides the value; that record is
not in the repository.

10 graded runs per model, 198 assertions each, 396 total, zero failures, zero corrective attempts.
`WP01` lane audit 21 checks PASS. No accuracy ranking between the two; the only repeated difference
is throughput (GPU1 24 % faster decode, 203.8 vs 163.8 t/s median over ~4,000 endurance requests).

Real-code tasks (REAL-01..04, acceptance drawn from repository code):

| task | baseline | Pi-Agent v3 s1.0 |
|---|---|---|
| REAL-01 `analyse_endurance.py` | 3/3, 29,144 reasoning | 3/3, 14,539 reasoning (−50 %) |
| REAL-02 flow42 validator | 2/2 then 1/2 | 2/2, 2/2 |
| REAL-03 flow42 parser | 2/2 | 2/2 |
| REAL-04 registry validator | 0/2, 0/2 | 0/2 |

REAL-04 fails on both arms; treat as task difficulty, not an arm difference. REAL-02's baseline
1/2 came after its grader was tightened (see F4), so pre-tightening REAL-02 acceptances are not
comparable across runs.

## D. Basalt operational record

Live GPU0 argv (verified from `/proc`, `basalt-gpu0.service`, started 2026-12-08 07:51 ET):

    basalt --serve --model basalt-nvfp4/Qwen4-35B-A3B-NVFP4.basalt --spec 8 --prefill auto
           --ple-io direct --relaxed-drafting 0.5 --prompt-cache 24 --checkpoint-pool-mib 4096
           --vram-reserve-mib 1024 --conversation-cache-mib 8192 --slots 8 --kv int8
           --max-context 524288 --max-running 24 --vision --gpu 0 --grammar on

**`--relaxed-drafting 0.5` is a lossy flag** and is the reason Basalt is a challenger and cannot be
compared to BASE-GSQ-001 on correctness until it is disabled. Integrity class of the flag is
documented in the engine's own `docs/precision/qwen38-flash-next.md`: it changes which token is
emitted under sampling, and the KLD gate cannot see it.

**Measured in service, 2026-12-08 10:35 ET** (from `journalctl --user -u basalt-gpu0.service`, the
engine's own per-request lines; three requests selected from a five-line window, not consecutive —
a 10:35:17 request sits between the second and third):

    pp=144491/143707c  0.1s   6287 t/s   tg=2229  413.7 t/s  acc=60%  ttft=0.1s
    pp=146760/146719c  0.1s        -     tg=449   463.2 t/s  acc=67%  ttft=0.1s
    pp=155622/147423c  0.6s  12698 t/s   tg=939   480.6 t/s  acc=63%  ttft=0.7s

Decode **410–481 t/s** on real traffic, prefill **6,287–12,698 t/s** at ~145k-token prompts. That is a
three-sample observation from live traffic, not an established operating envelope; a controlled run
is what would make it one.

Claimed smoke numbers (REAL-01 559 t/s 11/11, REAL-02 587 t/s 13/13, REAL-03 561 t/s 12/12, short
generation 491 t/s, long-prompt prefill ≈28,000 t/s) are **not present in this repository or in any
local Basalt evidence directory at the revision this book covers** — see section 10 of the
directive; the numbers are recorded here as owner-reported and **unverified locally**. The `11/11`,
`13/13`, `12/12` counts coincide exactly with the acceptance-assertion counts of REAL-01/02/03 in
section C, which suggests the throughput figures and the assertion counts come from two different
records. They must be re-derived from a single run before being quoted.

Operational comparison (supervisor overnight fleet record, 2026-12-08 06:48 ET): GPU0 Basalt
**11 assignments, median 10.6 min, mean 21.2 min**; GPU1 GSQ **12 assignments, median 19.0 min,
mean 21.3 min**. The figures quoted in the directive (9 accepted / median 10.4 min vs 6 accepted /
median 22.9 min) are an earlier snapshot of the same ledger and are **not reproducible from current
records**; both mixes are different assignments, so no accuracy comparison can be drawn from either.

## E2. QwenGuard deployment — done 2026-12-08 10:49 ET

The two findings in section E were acted on. Both guards now execute merged `main`:

    repo path      /home/joe/engines/llmsetup-main  (detached at 6c75807, PR #50 merge)
    unit change    ExecStart -> /home/joe/engines/llmsetup-main/tools/qwenguard/qwenguard.py
    rollback       ~/.config/systemd/user/qwenguard-gpu{0,1}.service.bak-20261208
                   (both restored with `cp` + `systemctl --user daemon-reload`)
    started        2026-12-08 10:49:46 ET, both units active
    suite          137 tests, `python3 -I -m unittest discover` -> OK

Live verification on the GPU1 lane (`:19098` -> `:18999`), three probes:

    requested reasoning 32768, max_tokens 40000  -> 200, X-QG-Incomplete: false
      metrics: reasoning_budget 31808 (window clamp), answer_space 8192, action clamp,
               finish stop, content "BUDGET-OK"
    max_tokens 10000, hard prompt                -> 200, X-QG-Incomplete: false
      metrics: reasoning_budget 1808, answer_space 8192, completion 3977, finish stop
    max_tokens 8400, prompt demanding 20k words  -> 200, X-QG-Incomplete: finish_reason=length
      metrics: reasoning_budget 256, answer_space 8144, completion 8400, incomplete true

So the ceiling claim (#50) and the truncation verdict (#46) are both live, in both states of the
verdict. A request that cannot be given MIN_ANSWER space is refused before generation:

    max_tokens 400 -> 413, action reject,
      "no answer space: ctx=262144 prompt=41 max_tokens=400 reasoning=256 answer_space=144 min_answer=512"

**PR #52 was closed, not merged.** Checked against `main`: `main` already derives
`MAX_REASONING` from `alloc.MAX_REASONING`, already honours a client budget up to the window, and
already **rejects** `0`/negative/boolean budgets that #52 treats as "absent" — merging it would have
regressed main. Its tests are also already on main. Independent Codex review of #52's head reached
the same conclusion from the opposite direction.

Remaining gap, unchanged: **GPU0 still has no guard in front of Basalt.** `qwenguard-gpu0` is now
running merged code but its upstream (`:18997`) has no listener; Basalt serves on `:19297` outside
any guard.

## E. Production configuration reconciliation (2026-12-08 10:05 ET)

| | GPU0 | GPU1 |
|---|---|---|
| engine | Basalt 0.7.1 (`/home/joe/engines/basalt-v0.7.1-linux-x64`) | llama.cpp `build-sm120` @ `72a780e6a6` |
| model | `Qwen4-35B-A3B-NVFP4.basalt` | `GSQ-RCO-IQ3_S-00001-of-00002.gguf` `8f6eca99…` |
| engram | in-pack | BF16 ngram `7acac59c…` via `--ple` |
| port | not serving HTTP at check time (`basalt-gpu0.service` alive, 26,158 MiB VRAM) | `127.0.0.1:18999` behind `qwenguard :19098` (`/health` ok) |
| ctx / KV | 524,288 / int8 | 262,144 / f16 |
| speculation | `--spec 8` + relaxed drafting 0.5 | `draft-mtp` n_max 2 |
| sampling | engine default | temp 1.0, top_p 0.95, top_k 20, min_p 0 |
| reasoning | engine default | `--reasoning-effort xhigh` |
| slot guards | `--max-running 24` | QwenGuard budget/truncation enforcement |

### Evidence classes

Repository facts and live observations are kept apart here, because they are established by different
means and can disagree. All live values below were captured in one command block at
**2026-12-08T10:48:19-05:00 on 5090FE**; the raw output is `reviews-20261208/production-receipt-20261208.txt`
outside this repository and is reproduced in the block below.

**Repository facts** (`git`, in a clone fetched this session):

- PR #50 merge commit `6c75807` landed **2026-12-08T06:30:24Z**.
- The `tools/qwenguard/` tree differs between the campaign branch and `main` by 12 files / +1,783 lines
  (`git diff --stat 262f7eb origin/main -- tools/qwenguard/`).
- `tools/qwenguard/alloc.py` on the campaign branch reads `MAX_REASONING = 16384` at line 14; on `main`
  after #50 the constant and the ceiling logic differ.
- PR #52 (`fix/qg-reasoning-ceiling`, head `a2c276fc165092caef77177912b8ee3d4246baac`) is **open** and
  based on `8b09964`, i.e. **before** #46 and #50. Merging it unreconciled would not carry main's
  truncation-verdict path.

**Live observations** (process and service state, timestamped):

    running_qwenguard:
      2756862 Mon Dec  7 14:10:16 2026 /usr/bin/python3 /home/joe/LLM-Setup/tools/qwenguard/qwenguard.py
      2756864 Mon Dec  7 14:10:16 2026 /usr/bin/python3 /home/joe/LLM-Setup/tools/qwenguard/qwenguard.py
    campaign_checkout_head: 262f7ebac3de0ae47c6758ba98f8613cf95f6c4d branch=baseline/base-gsq-001
    running_file_sha256:    d77961bd8f3b20d3cd3fdac2e8327513ad7c126c58eda4756d5a523fb98147b6
    gpu0_guard_health: {"error": "upstream unavailable: ... Connection refused"}
    gpu1_guard_health: {"status":"ok"}

Findings, stated at the strength the evidence supports:

1. **The running guard predates both #50 and #52 and executes the campaign branch.** The processes
   started 2026-12-07 14:10 ET and their on-disk file is the campaign checkout at `262f7eb`, whose
   `alloc.py` still reads `MAX_REASONING = 16384`. Python loads the source at start, so the running
   behaviour is at least as old as that revision. Production reasoning-budget behaviour is therefore
   **pre-#50**; this is an inference from process start time plus file revision, not a reading of the
   running process image.
2. **PR #52 is open and not deployed**, and would need a rebase onto `main` before it could be.
3. **GPU0 has no guard in front of it**: `qwenguard-gpu0.service` is active but its upstream (`:18997`)
   refuses, so Basalt is served on `:19297` with no reasoning-budget enforcement and no truncation
   verdict. GPU1's guard reports healthy.

## F. Integrity findings and corrections

These are recorded because they change what earlier numbers are allowed to mean.

1. **The n=24 baseline was never repeated.** `exp-00-baseline-20261207T205426.json` and
   `exp-00-baseline-20261207T211118.json` contain **24/24 identical outputs, token counts and
   verdicts** (identical `text_sha256`, identical completion tokens, identical acceptances); only
   the timing fields — wall clock, TTFT, decode rate — differ. Two records of the same answer set
   are not two independent draws, and the records alone cannot show whether one inference
   execution was reused. The published claim that "the baseline total is
   reproducible — 12/24 at 20:54 and 12/24 at 21:11, so the noise floor is ±0" does not hold, and
   the +2 accepted delta for Pi-Agent v3 has unknown run-to-run variance. n=24 means 4 draws per
   task, not 8. **No arm in section B has a repeated control.**
2. **The 20:54 shared-worktree pair is withdrawn** (both arms graded into one directory, one arm
   overwriting the other's `model_output.txt`). Excluded from all comparisons, per directive.
3. **Estimated reasoning tokens are not measured ones.** Arm rows carry `reasoning_tokens` (server
   reported) and `reasoning_tokens_est` (derived from character counts) side by side; early arms
   have `reasoning_tokens: null`. The book records the provenance in every row
   (`reasoning_tokens_source`) rather than summing the two.
4. **Two suite tasks were unsound — root-caused and fixed (PR #59, merged `6942baa5`).**
   `eng05-fresh` scored 0/4 on all eight arms because its prompt kept "the implementation below …
   find it, fix it" **after the code block was removed**, while also saying "implement this module
   from scratch", and never named the six result keys its hidden suite reads. The grader itself was
   sound: the reference implementation scores 28/28 and the delivered defect 21/28. `longctx-retrieval`
   rejected the equally correct `2026-11-30T06:12:44Z` and `25.7 GiB`, and accepted three correct
   lines followed by three contradictory ones because each value was an independent search. Formatting
   was therefore a confounder and contradictions could pass, so the 1/4–4/4 swing **cannot be
   attributed to retrieval skill**; these records also cannot show it contained none. The "fused s0.5
   takes 4/4 on longctx" reading is not usable as evidence for that adapter either way. Both tasks are
   fixed: `longctx_grade.py` requires exactly three lines with full value matches, and the eng05-fresh
   prompt states the exact public surface. `tools/campaign/checks/validate_eng_core.py` fails if either
   defect returns. Section B's numbers come from the **pre-fix** suite and the ranking there is not
   attributable until a corrected, budget-aware re-run.
5. **`repeats` in the arm spec was stale — fixed (PR #59).** The n=24 arms ran with `--repeats 4`
   (their run metadata records `repeats: 4`) while every committed spec declared `repeats: 2`; a
   re-run from the spec would have produced 12 rows and been compared against 24-row arms. PR #59 set
   the 24 committed specs to 4; PR #61 corrected the generator (`build_specs.py`), which still wrote
   2 and would have reintroduced the mismatch on the next regeneration.
6. **Truncation is unequal across arms and is counted as failure.** `attempted_acceptance` treats a
   truncated attempt as a wrong answer, and the arms differ: baseline 4/24 truncated, Pi-Agent v3
   2/24, Q8 engram 5/24 (from the per-arm summaries, where every truncated row is `accepted: false`).
   Acceptance comparisons are therefore confounded by token budget; these records do not estimate how
   much of the spread that accounts for, nor what the scores would be with a larger budget. Any
   re-measurement must either raise the completion budget or report first-pass acceptance among
   non-truncated attempts separately, and say which.
7. **Fused row order is correct but the verifier that says so is circular — and the behavioural test
   that was supposed to settle it is withdrawn.** (Claude review):
   `src/models/qwen4exp.cpp` takes qkv from offset 0 and gate from the following rows, so the
   converter matches the runtime; the verifier re-derives the same assumption. The behavioural test
   once proposed for this — fused @1.0 vs raw v3 @1.0 — is **withdrawn**: those are different source
   adapters (K2), so it compares artifacts rather than verifying row order. The packaging check that
   does apply is K1's byte-identical reconversion of the fused artifact from the raw weights.

## G. Open tests, in priority order

| priority | test | why | prerequisite |
|---|---|---|---|
| P0 | Basalt correctness with `--relaxed-drafting` disabled vs 0.5 | **done 2026-12-08** — 6 valid paired samples, byte-identical; 0.5 kept for throughput (K3) | — |
| P0 | Actual QwenGuard deployment + reasoning-budget verification | merged ≠ deployed (#50), #52 open, GPU0 unguarded | coordinated restart window, owner admission |
| P1 | Fused @1.0 vs raw Pi-v3 @1.0 behavioural equivalence | **withdrawn 2026-12-08** — false premise, different adapters; conversion proved reproducible instead (K1, K2) | — |
| P1 | Pi-Agent v3 and fused s0.5 ROI on real engineering tasks | only REAL-01 is matched so far | suite corrections (F4) |
| P1 | NInfer smoke test | only candidate changing both artifact and runtime | CUDA 13.4 deps, ~34 GB storage, free GPU |
| P1 | Re-measure section B on the corrected `eng-core` | the ranking is not attributable until a corrected, budget-aware re-run (F4, F6); **suite fix is merged** (#59, `6942baa5`), the measurement is not run | **blocked by the handover guard**, not by the suite. Observed 2026-12-08 (guard run with cwd = a campaign checkout): `REFUSED: release record is not sufficient authority` / `lane :18999 is held by an unknown process (pid 1176876, …/base-gsq-001-gpu1-18999.service)`. Needs owner authorization to stop/restore that unit for one bounded arm, or an owner-issued release record — minting one here would be self-authorization |
| P2 | New runtime/adapter candidates from the daily intelligence streams | keep the funnel fed | screening gates |

## H. Frontier watch (source-pinned, nothing downloaded or deployed on the strength of it)

| item | pin | relevance |
|---|---|---|
| Basalt 0.7.1 | `/home/joe/engines/basalt-v0.7.1-linux-x64` | deployed on GPU0 as challenger |
| NInfer | `neroued/Qwen4-35B-A3B-NInfer` @ `1aecb886299a`, runtime `Neroued/ninfer` | artifact+runtime swap, OpenAI+Anthropic surface |
| llama.cpp | tag `b13056`, commit `d7e1e79` | Qwen4-specific changes; isolated build only |
| NInfer MTP/DFlash2 | dflash2 companion `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7` | speculation order: off → MTP → DFlash2 |
| Strata | v0.2.28 (2026-12-05) | own model packs; ours unverified |
| EXL3 | Mia-AiLab 2.67 bpw, 12.99 GiB | different runtime, revisit only if NInfer fails |
| Looped Qwen4 | `sliderforthewin` | no GGUF |
| Engram quantisation/residency | Q8_0 `537fac733dd30320` | tested: ~no VRAM delta |
| Pascal SM61 expert caching | GTX 1080 Ti, MINI-PC | deferred, different host |

Apple Silicon MLX/Metal improvements are tracked in the daily review but have no lane on this fleet
and no entry here beyond `results/dual-gpu-ab-2026-12-07/reports/MAC_*`.

## I. Missing payloads (identified, not invented)

1. **Basalt smoke evidence** for the REAL-01/02/03 throughput numbers (559/587/561 t/s,
   491 t/s short, ≈28,000 t/s prefill). No local file, log or record contains them; the only nearby
   record is the unrelated `benchmarks/local-models/gyro-l-dual-rtx-5090-2026-11-06` campaign.
2. **The overnight assignment ledger** behind "9 accepted / 6 accepted". Current record shows
   11 and 12.
3. **The daily Qwen4 LoRA intelligence and Daily LLM Frontier Review transcripts.** Only their
   GitHub publications are reachable: `registry/qwen4-lora-intelligence.jsonl` and
   `registry/qwen4-lora-intelligence-coverage.json` live on `research/qwen4-lora-intelligence`
   (PR #39, still open) and are not yet merged into this book.
4. **PR #52 diff** is not reviewed here; the book records its open state only.

## K. Session results — 2026-12-08 (bounded tests, executed)

### K1. Adapter conversion validated end to end (P1, was open)

The question was "is the converted fused file a faithful version of its original artifact". It is,
and the answer did not need the raw adapter to be loadable:

    raw original    dymoo …Pi-Hermes-Concise-LoRA-unmerged-f16.gguf
                    sha256 017e35fd7c0659c898496ac9e05b7582016eebe2d6c8f456a00f5762611d3073
                    76,713,152 B — equals the publisher's lfs.oid exactly
    converter       tools/lora/fuse_qkv_gate.py (campaign branch, commit 61cca0c)
    reconversion    440 tensors emitted, 30 blocks fused, 220/220 targets resolve,
                    max |fused - concat| = 0.000e+00 over 30 blocks (float32)
    output sha256   6089d685da82553dc79c58a7df8669448df3da19cd04c907298f4523c2bf715a
    shipped file    same sha256 — **byte-identical**, not merely equivalent

So the fused artifact is a reproducible function of its original: re-running the converter on the
hash-verified raw file reproduces the shipped bytes exactly.

Provenance of each line above, all run on 5090FE at 2026-12-08 11:07–11:09 ET:

    sha256sum of the local raw adapter == 017e35fd…  (also equals the Hub x-linked-etag for
      revision 23d0a25a239bac33597a28826e2bcc0bbf802e0f, checked over HTTP at 11:08 ET)
    PYTHONPATH=<gguf-py> /usr/bin/python3 tools/lora/fuse_qkv_gate.py --check
      -> "blocks fused 30", "fused tensors 60", "tensors 440 emitted (380 carried over, 60 fused)",
         "targets 220 distinct, 220 resolve, 0 missing",
         "max |fused - concat| over 30 blocks = 0.000e+00 (float32)"
    PYTHONPATH=<gguf-py> /usr/bin/python3 tools/lora/fuse_qkv_gate.py --out <tmp>/reconverted-fused.gguf
      -> wrote 100,302,304 B; sha256sum equals the shipped file; cmp exits 0

### K2. The fused-vs-raw-v3 "equivalence test" was based on a false premise

The campaign proposed `fused @1.0 vs raw Pi-Agent v3 @1.0` as the clean packaging test, on the
stated grounds that they are "same underlying weights, different packaging (440 vs 250 tensors)".
They are not the same weights: the fused file is converted from **dymoo Pi-Hermes** (380 carried
tensors + 60 fused = 440), while Pi-Agent v3 is a different adapter with 250 tensors and a different
publisher. Run anyway as a controlled comparison it behaves exactly as that provenance predicts:

| prompt | raw v3 @1.0 vs fused @1.0 (greedy, speculation off) |
|---|---|
| arithmetic `4093*7919` | identical `32412467` |
| long-context recall | identical |
| code (`merge_intervals`) | diverges, char similarity 0.42–0.51 |
| reasoning (train catch-up) | diverges in phrasing, char similarity 0.10–0.26 |
| **same-arm control (raw vs raw, second run)** | **identical on all four prompts** |

Similarity bounds are the range over both raw/fused file pairs (`raw.json` vs `d-fused.json`, and
`d-raw-1.json` vs `d-fused.json`): code 0.42–0.51, reasoning 0.10–0.26.

The control matters: with speculation off and greedy decoding the harness is deterministic
(4/4 prompts byte-identical across two independent lane starts), so the fused/raw divergence is a
real behavioural difference between two different adapters, not nondeterminism. The correct
equivalence test is K1; this one should not be repeated as a packaging check.

### K3. Basalt relaxed drafting: outputs unchanged, throughput materially better with 0.5

The owner's question was whether disabling the lossy flag buys correctness and what productivity it
costs. Three experiments, all on the live GPU0 engine, and the first two cannot answer it:

1. **Per-request `relaxed_drafting: false` is not a control in this build.** The server validates and
   forwards the field (`serve/config.py:452`), the binary's strings contain only the CLI flag
   `--relaxed-drafting [P]` (6 hits), and 36 paired samples (24 short, 12 verbose at 900 tokens)
   came out **byte-identical** with rates 315.1 vs 313.1 t/s. That is consistent with the field
   having no request-level effect; either way it cannot be used to compare the two settings.
2. **An early restart-based comparison was void**: a second client connected to `:19297` during the
   0.5 arm and produced 20–25 s outliers, so its timings measured contention, not the flag.
3. **The valid comparison** — restart with the flag absent vs 0.5, six cache-defeating prompts
   (fixed nonces, so neither arm can be served from the prompt/conversation cache), identical seeds,
   900 completion tokens each:

| metric | exact (flag absent) | relaxed 0.5 |
|---|---|---|
| outputs identical to the other arm | 6 / 6 | 6 / 6 |
| mean wall per request | 8.61 s | 6.00 s |
| throughput | 104.5 t/s | 150.0 t/s (**+44 %**) |

**Warm re-measurement (added after review).** The six-pair comparison above ran on the first
requests after each restart, so it carries the cold-start penalty. Repeating the exact arm warm
(three warm-up generations, then six measured 900-token requests with fresh nonces) gives:

| arm | cold (first requests after restart) | warm |
|---|---|---|
| exact (flag absent) | 104.5 t/s | 372.7 t/s |
| relaxed 0.5 | 150.0 t/s | 456.1 t/s (515.8 t/s in a second warm sample) |

Two things follow. First, the direction is stable across warmth: the matched warm pair is **1.22×**
(456.1 / 372.7) and the matched cold pair is 1.44×, so the disposition does not depend on the
cold-start artefact. The 515.8 t/s figure is a second relaxed sample with no matched exact arm and
is reported as an observation, not used as a ratio. Second — and this
matters for every future comparison on this engine — **the cold-start penalty is 3–4×**: a
restart-and-measure design understates Basalt by that factor, and any placement or configuration arm
must be measured warm, or at least matched in warmth.

Concurrency caveat, stated rather than assumed: GPU1 was serving a live engineering card
(`t_eb2e050f`, FLOW42 reader) throughout the window, observed at 79–99 % utilisation immediately
before and after each arm, but the arm files themselves record only wall time, token counts, ids and
seeds — no GPU1 utilisation per request. Treat the arms as "measured with the second GPU busy", not
as an instrumented concurrency control.

**Treatment evidence, not assertion.** The engine prints its effective configuration and a warning
on every start, and the journal from this run shows both states:

    prefill=auto ple-io=direct relaxed-drafting=0.5  …  (3 starts, 3 × "warning: lossy flags enabled")
    prefill=auto ple-io=direct                      …  (the exact arm: field absent, no lossy warning)

**Disposition: keep `relaxed-drafting 0.5`.** Valid paired evidence is **6 samples** — the
cache-defeating pairs above, which are the only ones where both the setting was proven applied and
the load was matched. Two other sets are deliberately excluded from the count: the 36 per-request
pairs (the request field did not change treatment, so they compare 0.5 with 0.5) and the earlier
10 restart pairs (contaminated by a concurrent client, which is why experiment 2 above is void).
Within the 6 valid pairs the flag changed no output while disabling it costs ~30 % throughput. The
owner's rule — adopt the correctness-preserving setting when it carries no material productivity
penalty — is satisfied in the negative here: the penalty is material and no correctness gain was
observed. The engine's documentation remains correct that the flag *can* change a sampled token;
this workload has not produced such a case, and a workload that does (long creative sampling)
should be re-tested rather than assumed either way.

### K4. NInfer build — blocked on host packages, owner action required

Snapshot: 2026-12-08 11:00 ET on 5090FE.

Toolchain is present (CUDA 13.4, g++ 15.2, CMake 4.2.3, Ninja 1.13.2, compute capability 12.0) and
95 GB is free on `/`. Missing: `libjpeg-dev`, `libavcodec-dev`, `libavformat-dev`, `libavutil-dev`,
`libhwloc-dev`, `liburing-dev`, `libcurl4-openssl-dev` — none of the headers exist and there is no
passwordless sudo. That is a capability blocker for the agent, not a technical one:

    sudo apt-get install -y libjpeg-dev libavcodec-dev libavformat-dev libavutil-dev \
                            libhwloc-dev liburing-dev libcurl4-openssl-dev

Nothing else about NInfer is admitted or downloaded.

### K5. Host memory and swap — measured, cause identified, no action taken

Snapshot: 2026-12-08 11:05 ET, one `free -m`, `/proc/<pid>/status` and PSI read; not a time series.

At 11:05 ET: 32.7 GiB of swap in use of 64 GiB, `MemAvailable` 25 GiB, and memory PSI **0.00** at
all three windows — so the swap is cold, not an active thrash. The largest holders are not the
inference lanes:

| process | swap | note |
|---|---|---|
| `llama-server` pid 3629 (`--alias hindsight-extract`, `-ngl 0`) | 10.4 GB | CPU model, RSS 12.6 MB — fully paged out and idle |
| `hermes` profile environment pid 972042 | 8.1 GB | agent runtime, not inference |
| hindsight venv pid 3992286 | 1.9 GB | |
| STT uvicorn pid 3624 | 1.6 GB | |
| GSQ lane pid 4029313 | ~1.0 GB | |
| Basalt | 0.2 GB | |

A restart of the idle `hindsight-extract` lane would release roughly 10 GB of swap, but it is a
shared service with live connections and was not restarted at a guessed boundary. It needs a
Hindsight-safe window and should be done by whoever owns that service.

### K6. Storage reclaimed — 95 GB to 459 GB free (24 %)

Owner-authorised cleanup of recoverable model artifacts. Full inventory and recovery references:
`/home/joe/models/STORAGE-RECLAIM-20261208.md`.

| removed | size | why |
|---|---|---|
| `/home/joe/models/bakeoff` | 264 G | Qwen3.8-Flash-Next era quants (Q2_0, IQ3_XXS, UD-Q4_K_XL, 27B-UD-Q6_K, MTP sidecars), superseded by Qwen4; its UD-Q4_K_XL shard 1 was a 10,946,624 B **incomplete download** |
| `/home/joe/models/gyro-l` | 101 G | abliterated TQ3_0 variant; only references were a dead unit backup and archived lease files |

Preserved deliberately: `uds-a` (**is** the IQ4_XS rollback named in `BASE-GSQ-001/manifest.json`),
`gyro-l-tq3_0` (owner-approved precision baseline with pinned `SOURCE.txt`), `gsq-iq3`,
`basalt-nvfp4`, and `bakeoff-db` — a stopped 117 G Postgres cluster whose contents were not
itemised, so it was left alone rather than deleted blind.

Result: `/` went from 95 G free (95 % used) to 459 G free (75 % used).

### K7. PCIe placement verified under load

    GPU0  00000000:01:00.0  Gen5 x8   99 % util, 360 W, 48 °C   (max width 16, wired x8)
    GPU1  00000000:02:00.0  Gen5 x4   78 % util, 279 W, 60 °C   (max width 16, wired x4)

Both measured **while serving**, which matters: at full idle GPU0 reports `link.gen.current = 1`
(the link downclocks), so an idle sample would have recorded a false Gen1 link. Any future
placement measurement must sample during generation and take the maximum observed generation — the
resource sampler in `scratch/pcie/sampler.py` now reports `pcie_max_observed` as well as the last
sample for exactly this reason.

Receipt (2026-12-08 11:33–11:34 ET, GPU0 under a 900-token generation at 99 % / 360 W / 48 °C;
GPU1 serving its engineering card at 78 % / 279 W / 60 °C):

    $ nvidia-smi --query-gpu=index,utilization.gpu,power.draw,temperature.gpu,pcie.link.gen.current,pcie.link.width.current --format=csv,noheader
    0, 99 %, 359.93 W, 48, 5, 8
    1, 78 %, 278.72 W, 60, 5, 4
    (idle follow-up on GPU0: 0 %, 78 W, 39 C, gen 5, width 8 — and in one earlier fully-idle
     sample the same card reported gen 1, which is the downclock, not a degraded link)

This is a receipt of one observation window, not an independently re-verifiable live claim: a
reviewer sandbox without NVIDIA driver access cannot reproduce it.

Not available on this host: per-device PCIe TX/RX byte counters (no nvidia-smi or sysfs source);
host-memory bandwidth is not probed inside an engineering window. Both are recorded as unavailable
rather than estimated.

### K8. GPU0 guard now targets Basalt — observability yes, budget enforcement no

`qwenguard-gpu0` pointed at `:18997`, a port with no listener since Basalt took GPU0. Repointed to
`:19297` (backup `qwenguard-gpu0.service.bak-pre-basalt`). A live request through `:19097` returns
200 with `X-QG-Incomplete: false`, correct content, and a metrics row.

It does **not** enforce budgets on Basalt, and the reason is specific. Receipt (2026-12-08 11:31 ET,
request through `:19097` for `qwen4-35b-a3b`, `max_tokens` 300, temperature 0):

    HTTP/1.1 200 OK
    X-QG-Incomplete: false
    content: 'GUARD-BASALT-OK'   usage: prompt 33, completion 73
    metrics: action=passthrough_no_count  count_failed="input_tokens failed: HTTP Error 404: Not Found"
    $ curl -X POST :19297/v1/chat/completions/input_tokens
      {"error":{"type":"invalid_request_error","code":"unknown_url","message":"Invalid URL"}}
    $ curl -X POST :19297/tokenize -d '{"content":"hello world","parse_special":true}'
      {"tokens":[14556,1814,11,411,369,264,44424,21059]}

Basalt does not implement `/v1/chat/completions/input_tokens`, which is the exact template-rendered
count the guard uses before allocating. It does implement `/tokenize` (returns token ids), but a
concatenated-text approximation is not a template count and would mis-size the budget in the
dangerous direction. Basalt already allocates its own answer room ("thinking budget … output cap …
(answer-room auto)"), so the disposition is: guard provides metrics, sanitisation and the truncation
verdict on GPU0; budget enforcement stays on GPU1 where the llama.cpp endpoint exists. Recorded as a
known asymmetry, not claimed as solved.

### K9. Basalt service lifecycle fixed (persistent unit)

The transient `systemd-run` unit could not be restarted: `restart` recreates it without `MemoryMax`,
`WorkingDirectory` or `Environment=`, so the engine returned with a small default budget and failed
its own model check ("no model passed its checks"), leaving GPU0 dark. Replaced with a versioned
persistent unit plus a manager script (`configs/engines/`, this PR):

    manage.sh install | restart | status | stop | uninstall

Verified on this host: install → health in ~20 s; `restart` → healthy in 16 s with
`MemoryMax=51539607552`, `MemorySwapMax`, `WorkingDirectory`, `CUDA_VISIBLE_DEVICES=0`,
`StartLimitIntervalSec=5min` and `StartLimitBurst=3` all in effect, which is precisely what the
transient unit lost; config hash unchanged (`2ca51927…`). A deliberately staled installed unit made
`restart` **refuse** with "installed unit differs from the repository copy; run 'install' first",
so a restart cannot silently run old settings.

Scope: this fixes restart and rollback. It is not crash-loop protection — the unit now bounds
retries (3 per 5 minutes) rather than preventing a crash, and a launch failure still requires
`journalctl --user -u basalt-gpu0` to diagnose.

### K10. PCIe placement crossover: no large penalty detected, 4–9 % effects unresolved

Bounded crossover at an idle boundary. Design, stated so its limits are visible: one sequential
request stream per engine (the two run in parallel for the concurrent cells); `max_tokens` 900 as a
**cap** (several responses ended at `stop` earlier); a unique nonce on every request so nothing is
served from a prompt cache; six measured requests per cell; warm-up before each cell — **two to
four** requests per engine depending on the cell (3 for each of the four isolated cells and for the
slow concurrent cell; 4 and 2 for the two warm concurrent A runs; 2 for concurrent B); links sampled
under load, GPU0 `0000:01:00.0` Gen5 x8 and GPU1 `0000:02:00.0` Gen5 x4.

| engine | isolated GPU0 (x8) | isolated GPU1 (x4) | concurrent A | concurrent B |
|---|---|---|---|---|
| Basalt NVFP4 | 516.5 t/s | 495.2 t/s | 526.8 / 531.7 t/s | 527.4 t/s |
| BASE-GSQ-001 | 199.4 t/s | 218.5 t/s | 200.7 / 200.7 t/s | 204.6 t/s |

Aggregates: isolated A 735.0 t/s, isolated B 694.6 t/s, concurrent A 727.5 and 732.4 t/s,
concurrent B 732.0 t/s.

**What these data support.** No *large* placement effect and no *large* warm two-stream penalty were
detected. Basalt measured 4.3 % faster on the wider link, GSQ 9.6 % faster on the narrower one — the
opposite direction — and the warm concurrent totals sit within ~1 % of the isolated A total, with
GSQ about 8 % lower under concurrency (218.5 → 200.7). Nothing here justifies moving either engine.

**What they do not support.** They do not establish that a 4–9 % effect is absent or immaterial, and
they do not isolate link width from GPU identity, run order, clock state or other host conditions:
each cell is six requests inside one placement period. The spreads of paired log-rate differences
are about 6.2 % (Basalt) and 9.8 % (GSQ); a planning calculation for two-sided 5 % testing at 80 % power puts n ≈ 20 paired
requests for a 4 % Basalt effect and n ≈ 11 for a 9 % GSQ effect, and those are optimistic because a
whole cell shares one placement period. A repeatable 4–9 % claim needs multiple independently
repeated, counterbalanced A/B cycles with a predeclared practical threshold; a claim of "no material
effect" additionally needs an equivalence margin with a confidence interval inside it. Neither is
claimed here.

**The slow concurrent episode, stated at the strength of its evidence.** The first concurrent run
recorded Basalt 101.2 t/s and GSQ 59.5 t/s **despite three warm-up requests per engine**, so warm-up
was attempted and did not prevent it. Host-wide counters over that 119-second window coincide with
the slowdown: NVMe reads +4,152.2 MiB, `pswpout` +45,231 pages, `pgmajfault` +3,852, `io pressure
some` peaking at 65.07 % (62.65 % at the final sample), and GPU mean utilisation 63.3 % / 27.7 %.
The later warm runs recovered to 526.8–531.7 / 200.7 t/s. Cold page-cache faulting of the
host-resident tables is therefore a **likely contributor**, not an established exclusive cause:
these counters are host-wide, they do not attribute faults to a particular table, they do not
exclude concurrent memory pressure, and swap-out is not swap-in. The first number was not used; the
retraction is recorded because a convenient 5× contention story would have been wrong.

**Operational lesson from the failed config-B attempt.** The first swap failed to start Basalt at
all: the model's `gpu` field indexes the *visible device set*, not the physical GPU, so `gpu: "1"`
with `CUDA_VISIBLE_DEVICES=1` asked for a second device that the process could not see. Correct is
`gpu: "0"` plus `CUDA_VISIBLE_DEVICES=1`. The service hit its start limit after two retries, which
is the behaviour the unit's `StartLimitBurst=3` was added for — the bound worked and the failure was
visible rather than silent.

**Capacity claims deliberately withheld.** A two-engine, one-stream-per-engine probe says nothing
about "four concurrent assignments"; that needs its own four-stream test. The Q8 engram candidate is
21,760,487,616 B = **20.3 GiB (21.8 GB decimal)**, so it would roughly halve one host-resident table;
whether that reduces cold-start cost was not measured here. The earlier llama.cpp "<1 % decode
variation" result and the ~41 GiB table sizes come from prior records, not from these nine files.

### K11. What a re-measurement actually executes (harness invariants, merged PR #59/#60)

Seven review rounds attacked the harness and each attack was real, so the invariants are recorded
here as testable facts rather than intentions. `tools/campaign/checks/validate_eng_core.py` is the
executable form of this section.

| invariant | how it is enforced | how it was broken before |
|---|---|---|
| the grader is the one in the checkout | `checkrun.checks_argv` requires `[this interpreter, -I, tools/campaign/checks/<name>.py, …]` and refuses anything else, with no shell | the suite hardcoded `/home/joe/LLM-Setup`, so a corrected grader was never the one that ran |
| the grader cannot be swapped | no override exists; any inherited `CAMPAIGN_CHECKS` is refused; a symlinked checks directory is refused; every grader is pinned in `tools/campaign/checks/SHA256SUMS` and that manifest is pinned to the committed blobs in HEAD | a planted directory inside the tree, a symlink to another worktree, and `python3 -c "…" <grader>` each graded a forged answer as PASS |
| the suite the grader runs is pinned too | `checks/hidden_pin.py` verifies each hidden suite against `HIDDEN-SUITES.sha256`, and authenticates that manifest against its committed blob at HEAD (with Git environment variables stripped, so `GIT_DIR`/`GIT_WORK_TREE` cannot redirect it). No grader reads a suite path from the environment; a symlinked suite or manifest is refused (PR #62) | an inherited `ENG05_HIDDEN` pointed eng05 at a forged suite that scored 28/28 for a raising candidate; then editing the suite **and** its digest line still worked, because the manifest was an unauthenticated working-tree file; then `GIT_DIR` redirected the authentication itself |
| nothing runs before the grader | interpreter launched with `-I`, `PYTHON*` variables stripped, `PYTHONNOUSERSITE=1` | an inherited `PYTHONPATH` ran a `sitecustomize.py` that printed a marker and exited 0 |
| a candidate cannot certify itself | graders require the hidden suite's exit code and read the last summary line | a candidate printing `28/28` and then raising was graded 28/28 |
| the workdir is the one passed | `${VAR}` expands from the env mapping handed in, never the live process env; an unresolved variable raises | a literal `${CAMPAIGN_WORKDIR}` directory was created inside the checkout and 11 files were committed under it |
| arm size is reproducible | all 24 specs declare `repeats: 4`, matching the run metadata of the n=24 arms | specs declared 2; a re-run would have produced 12 rows |
| hidden test sources are not on main | five `test_*_hidden.py` files are excluded; `HIDDEN-SUITES.sha256` records all eleven hidden files | PR #59 claimed the exclusion and a later `git add -A` of mine silently undid it — the claim was verified against the tree, not the PR text, and corrected in #60 |

Restoring a grading checkout:

    git checkout origin/baseline/base-gsq-001 -- results/dual-gpu-ab-2026-12-07/eng
    sha256sum -c results/dual-gpu-ab-2026-12-07/eng/HIDDEN-SUITES.sha256      # 11/11 OK
    python3 tools/campaign/checks/validate_eng_core.py --require-hidden        # 19/19, exit 0

In a checkout without the sources the same command prints `PARTIAL: … absent`, exits 0, and
`--require-hidden` turns that into a failure — so a green exit never stands in for grading sign-off.

Not covered by any of it, and stated so it is not assumed: graders run unsandboxed; a *committed*
edit to a grader plus its `SHA256SUMS`, or to a hidden suite plus its manifest, passes — the pin
compares the working tree with HEAD, so HEAD itself is the trust anchor and commit review is what
establishes it. That is a diff for a reviewer, not something a runner can prove about itself.

## L. Open items after this session

| priority | item | state |
|---|---|---|
| P0 | GPU0 guard budget enforcement | **partly closed** — guard now targets Basalt and records metrics/verdict (K8); enforcement impossible without a template-count endpoint |
| P0 | PCIe placement crossover (config A vs B) | **done, narrow result** — no large placement or warm two-stream penalty detected; 4–9 % effects unresolved at this n (K10). Cold-start episode retracted as a contention claim |
| P1 | Pi-Agent v3 / fused s0.5 measured on real engineering tasks | partially — REAL-01 only; a Basalt worker card was run on a real DR100 remediation task instead |
| P1 | Re-measure section B on the corrected `eng-core` | **blocked** — suite fixed and merged (#59); guard observed refusing 2026-12-08 because `:18999` is held by the production lane while its release record attests that lane was released. Owner decision required (bounded stop/restore, or a release record) |
| P1 | NInfer build | blocked — **exact owner command in the report**; 8 dev packages absent, no passwordless sudo |
| P2 | New Pi-Agent KL-DPOP adapter (44,378,624 B, 2026-12-08) | unscreened |
| P2 | `relaxed_drafting` per-request support | documented by the vendor, absent from the 0.7.1 binary; upstream question |
| done | Basalt service lifecycle | persistent unit + `manage.sh`, restart proven (K9) |
| done | Storage headroom | 459 GB free / 24 % (K6) |

## J. Recommended next operational changes

1. ~~Disable `--relaxed-drafting` for a bounded correctness comparison~~ — done and **rejected**:
   disabling changed no output in the 6 valid paired samples and cost ~30 % throughput (cold
   matched pair), so 0.5 stays (K3). Restore point: `/home/joe/engines/basalt-gpu0.json.bak-20261208`, sha256 `2ca51927…`.
2. Deploy QwenGuard from a reviewed `main` (post-#50, with #52 decided) in a coordinated window,
   then prove the reasoning-budget ceiling on a live request and put GPU0 behind the same guard.
3. Keep BASE-GSQ-001 on GPU1 as the incumbent until a corrected suite re-measures section B; do not
   promote any adapter on the current ranking.
4. ~~Run the fused-vs-raw equivalence test~~ — replaced by the reproducible-conversion check (K1);
   what remains is a real-work ROI comparison, not an equivalence test.
5. Publish the Basalt smoke evidence or re-derive it from one run; do not quote the current numbers
   in any external report.

## M. Session results — 2026-12-08 evening (corrected suite, first arms; owner-authorized concurrent lanes)

Owner authorization received 2026-12-08 for bounded stop/reconfigure/test/restore of both lanes and for
concurrent testing. The handover guard was re-checked and **authorized** after the GPU1 lane was stopped
(the refused state recorded in L was a true record, not a stale one). Transfer record:
`issue #36 comment` (2026-12-08 16:25 ET), rollback `configs/baselines/BASE-GSQ-001/launch.sh 1 18999`.

### M1. First corrected-suite arm — adapter-free control, GPU1 `:18999` (BASE-GSQ-001 IQ3_S)

Artifact: `results/dual-gpu-ab-2026-12-07/experiments/exp-00-baseline-gpu1-20261208T164143.json`.
Spec: `tools/campaign/specs/exp-00-baseline-gpu1.json` (repeats 4, corrected prompts, 28-assertion ENG05).

| metric | value |
|---|---|
| requests / decided attempts | 24 / 21 |
| accepted (attempted) | 11 / 24 = 45.8 % |
| first pass of decided | 52.4 % |
| truncations | 3 (12.5 %) — reported separately, not counted as acceptance |
| accepted per hour | 40.33 |
| median wall | 25.8 s |
| completion tokens | 126,611 (93,001 reasoning; 8,455 reasoning per accepted; 11,510 tokens per accepted) |
| errors | 0 |

**Contention caveat, recorded rather than smoothed:** a Kanban worker (t_00e99f5c) was serving requests on
the same lane through the guard for the first ~15 min of this arm. The acceptance and token figures are
unaffected by that (they are per-attempt), but `accepted_per_hour` and `median_wall` include contention and
must not be compared to an isolated arm. A clean re-run is the correct input to any ranking.

**Not comparable to the historical table** (baseline 12/24 at 73.76/h): those numbers came from prompts that
never named the result surface and graders that rejected correct renderings. This arm is the first honest
denominator; it is a floor, not a regression.

### M2. Real engineering acceptance during the window — GPU1 ENG05 (t_00e99f5c)

The GSQ lane worker fixed the streaming-ledger defect (dead `sorted(...)` line that crashed `window()` on an
empty ledger; `<` vs `<=` half-open boundary). Supervisor-run hidden acceptance, not self-report:
`28/28 assertions passed; 28 executed, 0 not reached, 0 group(s) crashed` — `GRADE: 28/28 (required 28)`.
This is the first accepted engineering result measured on the corrected suite.

### M3. Basalt request-level qualification — GPU0 `:19297` (no restart, live lane)

| probe | result |
|---|---|
| multi-turn tool reliability | 3/3 — turn 1 emitted `read_file` with `{"path":"/etc/hostname"}`; turn 2 consumed the tool result and answered `The hostname is **5090FE**.`; turn 3 switched tools and emitted `{"a":"alpha","b":"beta"}` |
| completion budget | `max_tokens=64` → `finish_reason=length`, `completion_tokens=64` (honoured exactly) |
| over-budget request | HTTP **400** `request exceeds the context window: prompt (24) + max tokens (528384) exceeds the context (524288); requests are never truncated` — fails loudly |
| prompt-token accounting | 18,000 chars → `prompt_tokens=4029` (4.47 chars/token), completion 8 |
| empty completion | none — `finish_reason=stop`, 2 chars |

Two of these are properties worth keeping in the operational baseline: Basalt never truncates silently and it
refuses an impossible budget instead of clamping it. The tool chain is the first evidence for Basalt native
tool use; it is n=3 and must not be quoted as a reliability rate.

### M4. QwenGuard Basalt counting — implemented, accepted with corrections pending

`abb7f6f` (Claude, `feat/basalt-input-token-count`): every record now carries `count_status`
(`counted`/`no_mechanism`/`failed`), `count_precision` and `reasoning_budget_enforced`. `counted` uses the
upstream `/v1/chat/completions/input_tokens` endpoint and is labelled `upstream_chat_template_count` — it does
not claim independent exactness. Boolean/string/malformed replies are `failed`, not 1 token; 404/405/501 are
`no_mechanism`. 17 new tests; **154 tests OK** in the real environment (verified by the supervisor).

Codex's independent pass escalated on its sandbox (socket creation denied: 148 ran, 5 environmental errors) and
raised three real findings, not yet fixed: (a) "the no-mechanism body is forwarded unchanged" is false — chat
bodies are sanitized first, so `<|im_end|>` becomes `<\|im_end\|>`; (b) the `count_prompt_tokens` docstring still
says "Exact … matches generation", wider than the record label; (c) on the counted **reject** branch
`reasoning_budget_enforced=true` means "enforced by rejecting", not "budget injected". Fix those before this is
described as production-ready.

### M5. CPU inference reconciliation (read-only; nothing changed)

Answer to "why is a model running on CPU": there is exactly one CPU inference process on 5090FE —
`pid 3629`, `/home/joe/src/llama-gyro/build/bin/llama-server`, `--device none -ngl 0 -t 12`,
alias `hindsight-extract`, listening `:8091`, up 9 d 13 h, lifetime average 44.5 % of a core, **idle now**
(0.3 % sampled). It is the authorized Hindsight fallback, not drift, and it is left alone.

Routing is not drifted either: `hindsight.service` carries `HINDSIGHT_API_LLM_BASE_URL` and
`RETAIN_LLM_BASE_URL` = `https://mini-pc.taila85ffa.ts.net/v1`, model `bonsai25-27b-pascal` → MINI-PC, with
`:8091` as the declared local fallback; four `hindsight-mac-llm@*.service` units are **failed**, so the Mac
route is dead and any fallback lands on this CPU. That is the mechanism behind the CPU activity: extraction
that could not reach a remote endpoint executed locally. No supervisor overwrite, no endpoint change, and no
credential exposure found. MINI-PC answers (HTTP 401 to an unauthenticated probe — reachable, auth enforced).

### M6. Blockers that are now precise

- **NInfer**: all eight `-dev` packages are installed; the build failed only because `nvcc` is not on PATH.
  CUDA 13.4 exists at `/usr/local/cuda-13.4`. Build retried with `-DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.4/bin/nvcc`
  (no sudo, no package install). If that configure succeeds the previously "blocked" item becomes a build-time
  question only.
- **q35-gpu0 admission card** (`t_8eec10f6`) closed as obsolete: no such profile exists on disk and the lane it
  probes is retired. Replacement GPU0 admission evidence is the WP01 lane audit plus K10.
- **Member A** (`t_3a296271`) superseded by `t_8f66177a`: a **single-lane Basalt** ENG05 qualification, explicitly
  not a matched-model pair with the GSQ member. Engine equivalence is not claimed anywhere.

### M7. Basalt warm-state and concurrency — GPU0 `:19297` (no restart; greedy, 48 completion tokens)

Run in the order 1 → 2 → 4 streams with no warm-up, so the single-stream figure carries the cold-start cost:

| concurrent streams | wall | aggregate t/s | per-request t/s |
|---|---|---|---|
| 1 | 8.54 s | 5.6 | 5.6 (cold) |
| 2 | 2.93 s | 32.8 | 16.9 / 16.4 |
| 4 | 3.24 s | 59.3 | 14.9 / 14.9 / 14.9 / 14.9 |

Two things are worth recording and one is not. Worth recording: aggregate throughput scales close to linearly
from 2 to 4 streams (1.8×) with only ~12 % per-request degradation, and the four-stream split is exactly even —
Basalt batches concurrent requests well. Not worth recording: the 5.6 t/s single-stream number as a throughput
figure, because it was the first request after a long idle period and includes page-in. This is precisely the
K10 "warm a lane before measuring" rule; the arm was deliberately not warmed to show why the rule exists.

### M8. Production fault found and repaired — the retired IQ4_XS lane had both GPUs, Basalt was down

The handover guard refused the second campaign arm with `REFUSED: lane :18997 is held by an unknown process
(pid 8438, cgroup …/qwen4-lane-gpu0.service)`. That refusal was correct and pointed at a real fault, not at
bureaucracy. Investigation:

| finding | evidence |
|---|---|
| `qwen4-lane-gpu0.service` + `qwen4-lane-gpu1.service` were **still enabled** in `default.target.wants` | `systemctl --user is-enabled qwen4-lane-gpu0` → `enabled`; unit file dated Dec 5 |
| between them they held **both** RTX 5090s | `nvidia-smi --query-compute-apps`: pid 8438 → GPU0 23,900 MiB, pid 8440 → GPU1 23,900 MiB, both the Dec-5 `build-sm120/llama-server` running `UD-IQ4_XS` with the Q8 engram, alias `qwen4-iq4xs-q8engram-gpu0-qualification`, serving `:18997` |
| the production Basalt lane was **inactive** | `systemctl --user is-active basalt-gpu0` → `inactive (dead)`; `:19297/health` empty; its journal ends mid-generation |
| config of Basalt was untouched | `sha256sum /home/joe/engines/basalt-gpu0.json` → `2ca51927622690bd…` (the approved config) |

Repair (owner-authorized lane work, §6 of the directive — "reconcile the retired 18997 lane"):
`systemctl --user stop qwen4-lane-gpu0` → `disable qwen4-lane-gpu0` (removes `default.target.wants` symlink);
the GPU1 sibling was a separate unit process and was terminated by pid. Both GPUs returned to 36 MiB / 20 MiB.
`systemctl --user start basalt-gpu0` → `active`, `/health` `{"status":"ok","max_context":524288,…}`,
config hash unchanged. `handover-guard.sh check` then printed
`AUTHORISED: owner-authorized release, interval accepted, lanes released, baseline intact`.

**Operational consequence:** the retired qualification lane was restarting at login and re-acquiring both GPUs,
which is how a "production" lane can be dead while `systemctl status` on it looks merely inactive. Any future
"why is the GPU busy / why did the server stop" question must start with
`nvidia-smi --query-compute-apps=gpu_uuid,pid,used_memory` mapped to unit cgroups, not with the unit the operator
expects to be running. Qwen4 IQ4_XS is superseded by GSQ IQ3_S (GPU1) and Basalt NVFP4 (GPU0); its unit must stay
disabled unless the owner re-scopes it.

### M9. Second corrected-suite arm — Pi-Agent v3.0 scale 1.0 vs the adapter-free control (GPU1, same lane)

Artifacts: `exp-00-baseline-gpu1-20261208T164143.json` (control, M1) and
`exp-01-pi-v3-s1.0-20261208T172824.json` (adapter). Both repeats 4, corrected prompts, 28-assertion ENG05.

| metric | control | Pi-Agent v3.0 s1.0 | delta |
|---|---|---|---|
| accepted / attempted | 11 / 24 (45.8 %) | **17 / 24 (70.8 %)** | +25.0 pts |
| first pass of decided | 52.4 % | **81.0 %** | +28.6 pts |
| truncations | 3 (12.5 %) | 3 (12.5 %) | same, reported separately |
| completion tokens | 126,611 | 98,903 | −21.9 % |
| reasoning tokens | 93,001 | 75,507 | −18.8 % |
| reasoning per accepted | 8,455 | **4,442** | −47.5 % |
| tokens per accepted | 11,510 | **5,818** | −49.5 % |
| accepted per hour | 40.33 | 103.76 | see caveat |
| median wall | 25.8 s | 11.7 s | see caveat |
| errors | 0 | 0 | — |

Per task (accepted / 4): `eng05-fix` 4, `eng05-fresh` 2, **`eng06-analyser` 0**, `num-half-even` 3,
`serialize-contract` 4, `longctx-retrieval` 4.

**The ENG06 result independently reproduces the historical signal.** The Monday table had Pi-Agent v3.0 failing
ENG06 on all four attempts; on the corrected suite, with a different grader path and a 4×-repeated arm, it fails
0/4 again. That is a replicated per-task finding, not an aggregate artefact — exactly what the owner asked to
preserve.

**Caveat that limits the productivity columns:** the control arm was contended by a Kanban worker for its first
~15 minutes (M1); this arm ran clean. Acceptance and token figures are per-attempt and stand; `accepted_per_hour`
(40.33 vs 103.76) and `median_wall` are **not** a valid ROI comparison until the control is re-run on an idle lane.
The token deltas (−21.9 % completion, −49.5 % per accepted) are consistent with the historical −31.8 % claim in
direction and are larger here, which is what a corrected prompt surface would be expected to do: less flailing on
a task whose result keys are now actually named.

No ranking is published from these two arms. The fused Pi-Hermes arm stays blocked on the independent numerical
validation now running (M4/§4), and Q8 engram follows once the engram residency question is measurable.

### M10. Basalt speculation depth — 4 / 8 / 12, warm, lane restored (GPU0 `:19297`)

Method: for each depth, write `engine.spec`, restart `basalt-gpu0`, wait `/health`, **warm with a 24-token
generation**, then measure one greedy 200-token generation and a 4-stream concurrent batch (greedy, 64 tokens,
different lengths). Script: scratch `basalt_spec_sweep.py`; restore is in a `finally` block from the approved
backup. Final state: config hash `2ca51927622690bd…` (**identical to approved**), unit `active`, `/health` ok.

| depth | single 200-token decode | 4-stream aggregate | per-request spread |
|---|---|---|---|
| 4 | 337.7 t/s | 679.1 t/s | 183 / 225 / 338 / 284 |
| **8 (current)** | **345.0 t/s** | **842.4 t/s** | 215 / 304 / 291 / 452 |
| 12 | 341.6 t/s | 865.9 t/s | 216 / 335 / 318 / 497 |

Findings, stated at the strength the data supports:

1. **Single-stream decode is flat across 4–12** (337.7–345.0 t/s, a 2 % band). Speculation depth is not a
   single-request lever on this model — the draft acceptance rate, not the depth budget, is the binding factor.
2. **Depth 4 costs concurrency**: 679 vs 842 t/s aggregate (−19 %). Do not lower it.
3. **Depth 12 is not a demonstrated gain**: +2.8 % aggregate over 8 is inside the observed spread (per-request
   values range 216–497 within one arm), so it is indistinguishable. `engine.spec = 8` stays, which is also the
   provisional operational setting in the owner baseline. No change is proposed on this evidence.
4. The 4-stream metric is noisy because request lengths differ; any future depth decision needs a fixed-length
   concurrency probe (same prompt, same `max_tokens`) and more than one repetition per depth. Recording that as a
   method limitation rather than quoting 2.8 % as a result.

Operational note: the third restart hit systemd's start-limit (`start attempted too often`). The correct recovery
is `systemctl --user reset-failed basalt-gpu0` then `start`; the sweep now does this itself. A lane that looks
"failed" after a rapid series of restarts is rate-limited, not broken.

### M11. Q8 engram arm (GPU1 `:18999`, BF16 → Q8_0 engram, repeats 4)

Artifact: `exp-08-q8engram-gpu1-20261208T175540.json`. Control: `exp-00-baseline-gpu1` (BF16, same lane).

| metric | control (BF16) | Pi-Agent v3 s1.0 | Q8 engram |
|---|---|---|---|
| accepted / 24 | 11 (45.8 %) | 17 (70.8 %) | 16 (66.7 %) |
| first pass of decided | 52.4 % | 81.0 % | 80.0 % |
| truncations | 3 | 3 | **4** |
| median wall | 25.8 s | 11.7 s | 19.3 s |
| completion tokens | 126,611 | 98,903 | 128,638 |
| tokens per accepted | 11,510 | 5,818 | 8,040 |

Per task (accepted / 4) — the useful part, because the failure modes differ:

| task | control | Pi-Agent v3 | Q8 engram |
|---|---|---|---|
| eng05-fix | 1 | 4 | 4 |
| eng05-fresh | 0 | 2 | 2 |
| eng06-analyser | 1 | **0** | **2** |
| num-half-even | 1 | 3 | **0** |
| serialize-contract | 4 | 4 | 4 |
| longctx-retrieval | 4 | 4 | 4 |

**Two adapters with near-identical aggregate acceptance fail on opposite tasks.** Pi-Agent v3 trades away ENG06
(0/4, replicating the historical failure) while holding numeric discipline (num-half-even 3/4); Q8 engram keeps
half of ENG06 but loses num-half-even entirely (0/4). Aggregate "accepted" hides this completely, which is exactly
why the owner asked for per-task outcomes to be preserved. Neither is a general upgrade; they are different
failure profiles and the right choice depends on the engineering task category.

**Gap, stated plainly:** this arm's pre-registered claim was about *memory and swap* ("half the engram resident
set; must not change accepted rate"), and I did **not** capture `/proc` resident/swap figures for the two engrams.
The acceptance half of the claim is measured; the memory half is not, so the arm does not settle the engram
residency question it was created for. Re-running with `VmRSS`/`VmSwap` sampled per request is the next step, not
a new hypothesis.

## N. Post-reboot reconciliation — 2026-12-08 18:00–18:40 ET

The workstation rebooted at ~17:13. This section records what survived, what was rebuilt, and what the
reconciliation proved. Nothing completed before the reboot was restarted.

### N1. Lanes and guards, as found
| item | state on return | action |
|---|---|---|
| GPU0 Basalt `:19297` | active, `/health` ok, config `2ca51927622690bd…` | none needed |
| GPU0 guard `:19097` | active → Basalt | **verified by live request**: `ROUTE-OK`, finish `stop`, pt 30 |
| GPU1 GSQ `:18999` | **gone** (transient unit, laptop-style restart) | rebuilt as a persistent unit (N2) |
| GPU1 guard `:19098` | active | verified by live request after the lane returned |
| CPU `hindsight-extract` `:8091` | active (pid 8451), 3.0 GB resident, 0 % now | analysed, not changed (N4) |

### N2. GPU1 lane rebuilt with the Pi-Agent v3 adapter, version-controlled
`configs/baselines/BASE-GSQ-001/units/gsq-lane-gpu1-pi-v3.service` — the baseline argv plus
`--lora /home/joe/models/loras/qwen4-pi-agent-v3-lora-f16.gguf`, `MemoryMax=16G`, `CUDA_VISIBLE_DEVICES=1`.
Installed, `daemon-reload`, `start` → active; `/props` reports `Qwen4-35B-A3B-GSQ-RCO-IQ3_S…` with `n_ctx 262144`.
The lane was already serving work within a minute of coming up (178 requests logged in the first 12 minutes), so
the live qualification signal is being produced by real engineering, not by a benchmark.

### N3. Live assignments found running (left alone)
`dr100-engineering-control`: `t_4a2b91d4` BI8 order-gate inversion on the GPU1 worker (77 % GPU1) and
`t_303d7ab0` BI9 host-refactor acceptance on the GPU0 worker. Two productive assignments, one per lane — which is
why no campaign arm was started this hour: taking a lane would displace real engineering, and the owner's rule is
explicit that both GPUs are not to be taken for benchmarking without authorization.

### N4. CPU inference — answered conclusively, nothing changed
Mechanism is the declared design, not drift: `hindsight.service` runs the primary leg
(`HINDSIGHT_API_LLM_BASE_URL` = `https://mini-pc.taila85ffa.ts.net/v1`, `bonsai25-27b-pascal`, timeout 60 s) with a
declared failover leg 1 (`…_LLM_1_BASE_URL` = `http://127.0.0.1:8091/v1`, `hindsight-extract`, timeout 900 s),
strategy `{"mode":"failover","cooldown_seconds":60}` for **both** LLM and RETAIN scopes.

Evidence it has actually failed over: `hindsight-api` (pid 8579) holds CLOSE-WAIT sockets to `127.0.0.1:8091`
created after this boot, and the pre-reboot journal carries repeated
`slow llm call: scope=retain_extract_facts, model=openai/bonsai2…` lines around the batch_retain ops. Long
retain-extraction calls exceeding the 60 s primary timeout fail over to the CPU leg, which then runs with a 900 s
timeout — hence sustained CPU duty with an idle GPU fleet.

Primary is healthy, so the CPU leg is not being used for trivial reasons: a 511-prompt/200-completion extraction
took **9.6 s** (20.8 t/s) with hindsight's own key, and `/v1/models` returns 200 listing `bonsai25-27b-pascal`.
An unauthenticated probe returns 401 — that is auth enforcement, not an outage.

Proposed reviewed change (not applied): raise the **retain** scope primary timeout from 60 s to ~180 s while
leaving the fallback exactly where it is, so ordinary consolidation stops crossing the timeout. That is a config
edit to the hindsight env file and needs to be reviewed and version-controlled before it is live; disabling the
fallback is not the fix and was not done.

### N5. Claude package 2 completed by running its own test (the reboot killed the prose, not the work)
Claude's fused-adapter verification survived as `tools/lora/test_fused_equivalence.py` (557 lines) in an
uncommitted worktree. Executed against the real artifacts:

| check | result |
|---|---|
| source vs fused | 500/250 tensors, rank 32, alpha 64 → 440/220 tensors, ranks 32 + 64 |
| recomputation of every module | **250 modules bit-exact, max_abs 0.000e+00, max_rel_fro 0.000e+00** |
| folded scale | 60 fused modules: source scale 2.0 → artifact 1.0 |
| identity cross-check | residual 7.4e-09 (noise floor) |
| **16 distinct negative controls** (q/k swap; alpha=rank ×3 incl. SSM passthrough and kv-doubled; transposed A, reshaped A, reshaped B; head-group order ×3; deinterleaved q/gate; **gate-before-qkv ordering**; **extra target**; **missing target**; **duplicate destination**; **wrong dtype**) | all FAIL as required |
| suite | `Ran 7 tests in 48.583s — OK` |

So the fused artifact `6089d685…` **is** the correct conversion of `017e35fd…`, proven independently and
reproducibly. That is the condition the owner set for testing fused Pi-Hermes 0.5, and it is now satisfied.
PR #65 carries the test and the evidence log.

### N6. Claude package 1 hardened against Codex's three findings (PR #64)
`reasoning_budget_enforced` is now set per outcome rather than before allocation, with `budget_outcome` ∈
`allocated` / `rejected_by_guard` / `unenforced` — a 413 records `false` + `rejected_by_guard` because no budget
went upstream. The `count_prompt_tokens` docstring no longer says "exact"; it names the llama.cpp build it was
verified on and states that Basalt is recorded as `no_mechanism`, never as a count. The README stops claiming
byte-identical forwarding and names the sanitiser. **156 tests OK (skipped=1)** in the real environment; per-file
loop clean. Codex's 148-with-5-socket-errors result was its sandbox.

### N7. NInfer — build completed, smoke test blocked on an input format we do not hold

`cmake --preset rtx5090-release -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.4/bin/nvcc` + `cmake --build -j 6`
finished **884/884** and linked `apps/ninfer`, `apps/ninfer-serve`, `apps/ninfer-perplexity`; `--help` runs.
The earlier "eight `-dev` packages missing, sudo required" blocker was wrong in both parts: the packages were
already installed and the only real problem was `nvcc` not being on PATH.

The converter (`python -m tools.convert`, 11 official recipes including `qwen4_35b_a3b`) needs Python `torch`
and `numpy`; both are now installed in `/home/joe/src/ninfer/.venv-convert` (956 MB, CPU wheel, no sudo, no
metered usage) and the CLI works.

Remaining blocker, measured rather than guessed: **the converter reads HF safetensors checkpoints only.**
`grep -rl gguf tools/` → 0 files; `grep -rl safetensors tools/` → 28 files. Every model on this host is a GGUF
(`gsq-iq3`, `basalt-nvfp4`, `DaisyRose-27B-BF16`), so there is nothing for the converter to consume. Producing a
`.ninfer` artifact means obtaining an HF-format checkpoint (hundreds of GB for 35B), which is an owner decision
about bandwidth and disk, not a dependency that can be installed. The smoke test therefore cannot run beside the
live engineering lanes and was not started.

## O. Gateway disconnect defect — mechanism, upstream applicability, fix set (2026-12-08)

Installed: `v0.23.6+3526.g7151a32` (upstream `fd383f04`), `/home/joe/.hermes/hermes-agent` @ `7151a32`.

### O1. Mechanism, established from source plus logs rather than inference

- Gateway process never failed: MainPID 8420, `NRestarts=0` across the 18:23:04 event.
- The server did not close those sockets. Starlette reports `WebSocketDisconnect error=` with an **empty**
  message when uvicorn hands it `ClientDisconnected(OSError)`; a server-initiated close would read
  `Cannot call "send" once a close message has been sent`. The journal has no `ws send deadline exceeded` line,
  so the 30 s deadline path (`tui_gateway/ws.py:94,303`) did not fire either.
- **The client closed, because its own keepalive timed out.** The server deliberately sends **no** protocol
  pings on a loopback bind (`hermes_cli/web_server_keepalive.py:78-79`, rationale: pings run on the agent event
  loop, which a GIL-holding call can starve), but the Python client still dials with `websockets`' 20 s/20 s
  defaults (`hermes_cli/gateway_client.py:390`) and has no `gateway.ping` fallback. When the loop stalls, the
  client stops receiving pong and closes with 1006 — which the user sees as "turn outcome is unknown".
- Corroborating gap: the once-a-minute housekeeping tick is missing between 18:21:06 and 18:23:05, and there are
  no gateway log lines in that window. (Caveat: that tick runs on its own thread, so it is corroboration, not
  proof of a loop stall.)
- **The turn is not lost.** The read loop ends, the in-flight handler completes, and
  `authority_connection.close()` → `AuthorityConnection._teardown` (`gateway/session_controls.py:1081-1104`)
  only detaches the connection from the session's subscriber set. ACP sessions go through
  `end_idle_acp_session`; other local sessions arm `sessions.orphan_end_grace_s` (default 300 s).

### O2. Upstream applicability — checked in our tree, not assumed

| issue | state | in our tree? |
|---|---|---|
| #154910 | closed 2026-12-07, `2bd378ed1b8d` | **absent** — no `ping_interval` in `gateway_client.py` |
| #145215 | closed, `bf0203a794` | **present** — 8 MiB default frame |
| #96948 | open | **present** — `_WS_WRITE_TIMEOUT_S = 10.0`; did not fire here |
| #145062 | closed | **fix present** — `kanban_owner_recovery.py` |
| #141971 | open | matches the symptom; **no upstream fix** |

### O3. Reconciliation already exists server-side; the gap is the client

`session_admissions` (state.db) carries `admission_id`, `status` ∈ queued/started/terminal/unknown, `outcome`,
with a uniqueness constraint on `(principal_id, target_session_id, request_id)`. `prompt.receipt`
(`gateway/session_controls.py:969` → `gateway/session_authority.py:1030`) returns the status, and with
`include_result: true` the stored result via `admission_result`. `session.events.since` replays events, and
`prompt.resolve_unknown` exists for genuinely unknown turns. The **ACP adapter** raises `_lost_failure`
immediately (`acp_adapter/gateway_server.py:716-720`) without ever calling `prompt.receipt` — that is why a
recoverable turn is reported as unknown.

### O4. Fix set (source patches need the coordinated window; none applied)

1. **Client keepalive on loopback** — `gateway_client.py:390`: pass `ping_interval=None, ping_timeout=None`
   when the host is `127.0.0.1`/`::1`/`localhost`, matching the server's own loopback policy. Half-open sockets
   are impossible on loopback, so this only removes a false-positive close path.
2. **Classify the post-send disconnect** — `tui_gateway/ws.py:708-714`: starlette's `WebSocketDisconnected` is a
   `RuntimeError` and is not caught as a disconnect, so it falls through to the generic handler and emits the
   ERROR traceback seen in the journal. Catch it and set `disconnect_reason="client_disconnect(after_send_failure)"`.
3. **Reconcile instead of declaring unknown** — `acp_adapter/gateway_server.py:716`: before raising
   `_lost_failure`, poll `prompt.receipt(include_result=True)` for up to ~120 s; terminal → return the outcome,
   `unknown` → existing recovery, queued/started → keep waiting. Restructuring note: the poll must run outside
   `async with self._changed`.
4. Tests required per AGENTS.md: an E2E that drops the socket mid-turn and asserts the prompt resolves to
   `end_turn`, and one that a loopback `connect_gateway` survives a 60 s server-loop stall.

### O5. Operational pattern — qualified now, needs no restart

Durability matrix from source: cron records each attempt in `cron/executions.db` before dispatch; Kanban keeps
`tasks`/`task_runs` as durable rows; `terminal(background=true, persist_on_release=true)` is explicitly skipped
by lifecycle cleanup (`terminal_backends/process_registry.py:2094`); the admission queue stores queued and
terminal work in `session_admissions`. `GET /v1/runs/{run_id}/events` is SSE with `Last-Event-ID` replay,
independent of the interactive socket.

Acceptance actually executed:

| check | result |
|---|---|
| 120 s job dispatched with `persist_on_release` | ran in its own scope `hermes-worker-proc_421b5ea925dd.scope`, `elapsed:120`, `runs:1` |
| duplicate dispatch with a stable idempotency key | `hermes kanban create --idempotency-key acc-20261208-ws-proof` twice → **same id `t_657bc397`** both times, then archived |
| gateway health across both | PID 8420, `NRestarts=0` |

So supervisory continuity no longer needs a multi-hour interactive turn held open by 540 s sleeps: put the unit
on a Kanban card with `--goal` and a stable `--idempotency-key`, let the dispatcher own execution, and reconcile
via `prompt.receipt` / `kanban show` / the SSE feed. Not executed: a deliberate socket-kill against the
production gateway (endpoint not identified without more probing; refused to cut a live client's connection
while cards held the lanes) — that belongs in the coordinated window on `hermes serve --isolated`.

### M12. Fused Pi-Hermes s0.5 arm — the previously gated configuration (GPU1, repeats 4)

Gate satisfied first: the conversion is proven bit-exact (250 modules, `max_abs 0.000e+00`, 16 negative controls
failing as required), so this is the first fused-arm measurement that is not resting on a conversion claim.
Artifact `exp-01-pi-fused-s0.5-20261208T191908.json`; lane restored to the standing `gsq-lane-gpu1-pi-v3` unit
afterwards (`active`).

| metric | control (BF16) | Pi-Agent v3 s1.0 | **fused Pi s0.5** | Q8 engram |
|---|---|---|---|---|
| accepted / 24 | 11 (45.8 %) | 17 (70.8 %) | **16 (66.7 %)** | 16 (66.7 %) |
| first pass of decided | 52.4 % | 81.0 % | 72.7 % | 80.0 % |
| truncations | 3 | 3 | **2** | 4 |
| median wall | 25.8 s | 11.7 s | 35.6 s | 19.3 s |
| tokens per accepted | 11,510 | 5,818 | 6,175 | 8,040 |
| errors | 0 | 0 | 0 | 0 |

Per task (accepted / 4):

| task | control | Pi-Agent v3 | fused 0.5 | Q8 engram |
|---|---|---|---|---|
| eng05-fix | 1 | 4 | 4 | 4 |
| eng05-fresh | 0 | 2 | 2 | 2 |
| eng06-analyser | 1 | **0** | **1** | 2 |
| num-half-even | 1 | 3 | 1 | **0** |
| serialize-contract | 4 | 4 | 4 | 4 |
| longctx-retrieval | 4 | 4 | 4 | 4 |

**This reproduces the historical direction on ENG06, on a corrected suite.** The Monday table claimed fused Pi 0.5
"retained baseline 2/4" on ENG06 while Pi-Agent v3 failed it 0/4. Measured here: fused 0.5 scores 1/4 — exactly
the control's 1/4 — while Pi-Agent v3 scores 0/4. The absolute number differs because the grader is the corrected
one (four accepted renderings, 28 assertions), but the *ordering* is reproduced independently: fused 0.5 keeps
whatever ENG06 capability the base model has, and the unfused Pi-Agent v3 loses it. Three arms now agree on that
ordering (engram 2 > fused 0.5 = control 1 > pi-v3 0).

Also worth recording, and not a win: fused 0.5 has the **slowest** median wall (35.6 s vs 11.7 s for pi-v3) with
the **fewest** truncations. Fewer truncations and longer walls are consistent — it finishes long attempts instead
of hitting the cap — but the throughput figure is single-run and should not be quoted as a rate.

**Not a general upgrade.** Fused 0.5 buys no acceptance over pi-v3 (16 vs 17), loses num-half-even (1/4 vs 3/4),
and costs ~3× the median wall. Its only distinct advantage is preserving ENG06. Operational choice therefore
depends on task mix, which is exactly the per-task argument this book keeps making.
