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
| Magnitude 0.3.24 (MacBook Air M3) | engine `0.3.24` rev 95; `empero-ai/Qwen3.8-9B-Distill-GGUF` Q4_K_M, file sha256 `df13d660…` | TESTED | 3/3 Hermes tasks; 52.7 acc/h vs MLX 68.3; 64 k retrieval verified; −59 % sustained; see section O | no (MLX baseline retained) |

| Dory 2.0 4B Q5_K_M (MINI-PC GTX 1080 Ti) | model `ddfb10832bf785a4`, engine `a14aa77e4d49aaf9`, source `c7a2009584dce855` | REJECTED | [Dec 26 matched Hindsight benchmark](../benchmarks/mini-dory2-20261226/README.md): k=2/k=4 10/14 vs Bonsai 13/14; slower, 1.88×/1.94× tokens; owner retired candidate | no |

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

### K6a. Model storage retirement — 2026-12-08 evening

The follow-on owner-authorised cleanup started at 480,214,953,984 B free on the Lexar
NM1090 PRO root filesystem (UUID `8a30a4d0-1f6c-46fb-941a-3c52f6d91455`). It ended at
612,966,076,416 B free: **30.4 % free**, a net gain of 132,751,122,432 B. The four
operations released 132,778,180,608 allocated bytes; the small difference is concurrent
filesystem activity. This is additional to K6, not a recount of the earlier 365 G cleanup.

| operation | allocated bytes freed | disposition |
|---|---:|---|
| Deduplicated the UD-IQ4_XS rollback's Q8 Engram path against the identical GSQ Q8 Engram inode | 21,760,495,616 | Both paths retained as hard links; sha256 `537fac733dd30320…` verified |
| Deleted Dec 7 re-release GSQ IQ3_S file | 16,613,957,632 | Explicitly rejected; frozen pre-update IQ3_S remains active on GPU1 |
| Deleted all 18 DaisyRose BF16 safetensors source shards | 55,563,112,448 | Every shard matched the pinned upstream LFS hash; runnable GGUF and projector retained |
| Deleted Tiel-Coder UD-Q8_K_XL GGUF | 38,840,614,912 | No configured service or current queue entry, GPU NO-GO metadata screen; exact upstream revision and local hash matched |

The machine-readable [storage inventory](STORAGE_INVENTORY_20261208.json) records each deleted
file's path, byte count, SHA256, pinned recovery URL, dependency group and reason. It also records
the active, rollback, admitted, archive and unresolved groups. Windows NTFS was inspected read-only;
its `hiberfil.sys` and unverified safe-write state precluded archival writes. The Samsung 500 GB
SSD had only 48,844,808,192 B free and was not filled further. Unique older Basalt conversion,
the deferred Q4_K_XL pair and the DaisyRose GGUF remain on the primary NVMe pending safe archive
capacity. No live mapped model, current inference configuration, service or worktree changed.

For each subsequent qualification closeout, classify the full artifact dependency group with
the test result. Before retirement, check the active service argv, mappings, open descriptors,
qualification leases and worker references; pin upstream revision and per-file hash; preserve
unique conversions and evidence; then delete rejected recoverable groups or copy and verify
archival groups before unlinking source files. Keep HOT active weights, WARM admitted tests and
rollback, and COLD upstream-recoverable or verified archive artifacts in the inventory.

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

## N. Session results — 2026-12-09 (overnight optimization, post-M12)

Owner directive `7fef38b5cb65985d…` (`results/dual-gpu-ab-2026-12-07/owner-directives/2026-12-09-overnight-model-optimization.md`).
Full working record: `results/dual-gpu-ab-2026-12-07/reports/CAMPAIGN-20261209-LEDGER.md`; raw arm
records `results/dual-gpu-ab-2026-12-07/experiments/*.json`; invalidated records quarantined in
`experiments/invalid/` with their reasons. Corrected suite = 6 tasks x 4 attempts, hidden suites
pinned, same graders for every arm.

### N1. The installed foundation did **not** contain the Dec-7 MTP head

Our IQ3_S file hashed `8f6eca998b30c253…`, which is exactly the patch manifest's `old_sha256` for that
build. Hub current is `4177fa7433d4f4d9…`. The ISTA patch (486,792,192 B, `05cb20f2a2d2b785…`, 30
tensors in `blk.40`) was applied to a **separate copy**; the copy now hashes `4177fa74…` and the
original is byte-identical to before. The shared HF cache was not touched
(`blk.40` is the MTP head; every trunk byte is unchanged).

### N2. The patched head is a throughput improvement, not a correctness change

| arm (GPU1, v3 s1.0, n-max 2) | accepted | trunc | p50 | tok/accepted | acc/h | draft acceptance |
|---|---|---|---|---|---|---|
| old head — fixed-length bench only | — | — | — | — | — | 1,312/2,472 = 53.1 % |
| **patched head — full suite** | **19/24** | 3 | 8.97 s | **5,010** | 149.4 | 1,402/2,292 = 61.2 % bench; 54,781/80,782 = 67.8 % over the suite |
| M12 reference, old head (same adapter) | 17/24 | 3 | 11.7 s | 5,818 | — | not recorded at the time |

Per task on the patched head: eng05-fix 4/4, eng05-fresh 3/4, eng06 1/4, num-half-even 3/4,
serialize 4/4, longctx 4/4. Observed: draft acceptance +8 pp and tokens/accepted -14 % at equal-or-better
acceptance, which is the mechanism the patch claims. Two limits on that sentence: the +2/24 is inside
noise for n=24, and the M12 reference was measured in a different session with the GPU shared all
window, so there is no paired control — the -14 % is a difference between two configurations, not an
isolated effect of the patch. What the record supports is "no regression observed, and drafts are
accepted far more often", not proven noninferiority.

### N3. Pi-Agent v4.0 (released 07:37Z today) gives no gain at a higher token cost

| arm (patched head, scale 1.0, n-max 2) | accepted | trunc | p50 | tok/accepted | acc/h |
|---|---|---|---|---|---|
| v3.0 (`a5f6a4c7…`) | **19/24** | 3 | 8.97 s | **5,010** | **149.4** |
| v4.0 (`2b3c5da5…`) | 16/24 | 3 | 8.00 s | 6,488 | 119.6 |

The loss is concentrated where this suite is analytical: eng05-fresh 2/4 vs 3/4, num-half-even 1/4 vs
3/4; equal on eng05-fix (4/4), eng06 (1/4), serialize (4/4), longctx (4/4). v4's own claim is about
live Pi multi-repo SWE runs, which this suite does not measure. Status: **REJECTED for our workload**,
not "worse in general". n=24 gives 6 v3-only vs 3 v4-only matched outcomes (exact McNemar p=0.51), so
the honest statement is "no gain demonstrated, at higher token cost", not proof of inferiority — and
the corrected-suite ranking must not be read as a stable ordering, since 12 of 24 attempts is a small
sample either way.

### N4. LoRA scale: 1.0 > 0.75 > 0.5, and the cost is tokens

Screening arms (12 attempts each, same seeds as the first two reps of the n=24 control):

| scale | accepted | trunc | p50 | tok/accepted |
|---|---|---|---|---|
| 1.0 (exp-31 reps 0-1) | **10/12** | 1 | 9.1 s | **3,859.5** |
| 0.75 | 7/12 | 4 | 18.4 s | 9,660 |
| 0.5 | 6/12 | 4 | 20.0 s | 10,450 |

Halving the adapter doubles the token cost and loses the numeric task entirely (num-half-even 0/2 at
both 0.75 and 0.5 vs 2/2 at 1.0). Recommend scale 1.0; the K2 finding that the *fused* adapter is a
different object still stands, so this is not the fused-s0.5 arm repeated.

### N5. Basalt (GPU0): effort does not matter at matched budget; budget does

| arm | accepted | trunc | p50 | tok/accepted | acc/h |
|---|---|---|---|---|---|
| high / 16384 | **16/24** | 0 | 8.17 s | 8,611 | 203.3 |
| xhigh / 16384 | **16/24** | 0 | 5.73 s | 8,854 | 188.2 |
| high / 8192 | 13/24 | 7 | 5.64 s | 7,264 | 251.1 |
| xhigh / 8192 | 15/24 | 5 | 5.65 s | 6,267 | 310.3 |

high vs xhigh is a tie at 16/24 both, with `high` using fewer tokens; the higher acc/h at 8192 is
bought with truncated answers (eng06 and eng05-fresh hit the cap), so 16384 stays. Basalt is the
fastest qualified lane measured (203 acc/h vs 149 on GPU1); both lanes solved the independent holdout
8/8, so it separates throughput, not knowledge.

### N6. ENG06: the failure is not (only) budget, and not the adapter alone

Four cells per adapter setting on the patched head, same seeds, one lane load each
(`eng06-matrix-v3`, `eng06-matrix-none`; lane identity asserted from `/v1/models` before measuring):

| cell | v3 s1.0 | no adapter |
|---|---|---|
| xhigh / 16384 | 1/4 (1 length) | 2/4 (1 length) |
| high / 16384 | 0/4 (1 length) | not run |
| xhigh / 32768 | 0/2 (1 length — generated the full 32,768) | not run |
| high / 32768 | 0/2 | **2/2** |

The adapter is the cause: 1 acceptance in 12 adapter attempts across four conditions, against 4/6 for the base
model (only two no-adapter cells were run). Budget is not the fix (doubling left the adapter at 0/2 and one attempt ran the whole 32,768
without converging); effort is not the lever (high 0/4 vs xhigh 1/4 with the adapter is noise). The
control's best cell is high/32768 at 2/2, so 16384 is marginal for the base model and irrelevant for
the adapter. **Do not route analyser-class work through the adapter.**

### N7. Q8 vs BF16 engram: measured, not inferred from file size

Measured on the same lane, same workload, sampler at 1 Hz (`engram-bf16-mem`, `engram-q8-mem`):

| | BF16 (41.0 GB file) | Q8_0 (21.8 GB file) |
|---|---|---|
| peak VmRSS | 2,168,060 kB | 2,175,448 kB |
| peak PSS | 2,106,395 kB | 2,113,921 kB |
| peak anonymous | 1,589,628 kB | 1,590,060 kB |
| VmSwap held | 215,152 kB | 214,472 kB |
| MemAvailable low | 46.85 GB | 46.98 GB |
| swap-in during load+workload | +85,402 pages | +85,994 pages |
| major faults | +67,094 | +55,119 |
| sectors read | **+2,785,744 (~1.42 GB)** | **+1,624,168 (~0.83 GB)** |

Q8 halves the file and cuts storage reads by 42 %; it does **not** lower host memory (resident, PSS,
anonymous and swap are within 0.4 %; PSS differs by 0.36 %) and does not reduce swap-in. The memory gap is closed: the Q8
table buys I/O, not RAM, and nothing here supports promoting it on memory grounds.

### N8. Independent holdout tasks (authored by Codex today, not by the supervisor)

`tools/campaign/suites/eng-analytic.jsonl`: `eng07-numeric` (exact fixed-point statistics,
nearest-rank percentiles, half-even rounding, population variance, invalid-argument contracts) and
`eng08-concurrency` (linearization and idempotency defects in a concurrent latest-contribution
aggregator). Graders carry 56 and 35 assertions with 9 negative controls each and a hang control; the
self-test proves reference PASS / wrong FAIL across fenced, unfenced, CRLF, multi-block, stdout-spoof,
syntax-error and timeout inputs.

| lane | eng07 | eng08 | accepted |
|---|---|---|---|
| Basalt high/16384 | 4/4 | 4/4 | **8/8** |
| Basalt xhigh/16384 | 3/4 | 4/4 | 7/8 |
| GPU1 v3 s1.0 (patched) | 4/4 | 4/4 | **8/8** (p50 23.5 s, 173/h) |

Independent review (Codex, `reviews/codex-evidence-review-20261209.md`) found a false-PASS path in
`eng07` — invalid `places` was only exercised on empty input — which is now fixed with non-empty
controls and a permanent mutation control (`checks/selftest/eng07_places_only_empty.py`); regrading
tonight's holdout outputs changed no verdict.

### N9. Frozen four-hour endurance

**Verdict: ACCEPTED.** No restart, no dead worker, no grader fault, coverage inside the declared window.

Interval 4.0 h declared, 4.00 h observed; coverage
0.9833 of the scheduled graded attempts; transport failures 0;
truncated graded attempts 6; lane restarts 0; dead workers
0. Frozen manifest and both lane specs were hashed at freeze time and the
qualification lease blocked dispatchers for the whole interval (`SKIP qualification lease active` in
`dispatch-tick.log` every tick).

| lane | graded | accepted | rate | p50 | p95 | sustained-load requests |
|---|---|---|---|---|---|---|
| gpu0-basalt | 30 | 23 | 77 % | 3.7 s | 28.6 s | 4200 |
| gpu1 | 29 | 19 | 66 % | 10.6 s | 82.4 s | 3438 |

Drift probes (fixed-length, greedy, every 10 min; draft acceptance is the interval total):

| lane | probes | first t/s | p50 t/s | last t/s | draft acceptance |
|---|---|---|---|---|---|
| gpu0-basalt | 24 | 166 | 641 | 588 | 73.8 % |
| gpu1 | 24 | 217 | 261 | 263 | 88.0 % |

Per task over the interval:
- **gpu0-basalt**: eng05-fix 5/5, eng05-fresh 2/5, eng06-analyser 4/5, longctx-retrieval 5/5, num-half-even 2/5, serialize-contract 5/5
- **gpu1**: eng05-fix 5/5, eng05-fresh 3/5, eng06-analyser 2/5, longctx-retrieval 4/4, num-half-even 0/5, serialize-contract 5/5

Resources: peak GPU temperature 54 C, peak board power 377 W,
VRAM peak 25864 MiB, MemAvailable low 26.3 GB,
swap floor 1.8 GB, 477 telemetry samples.

Reading it: both lanes stayed up and kept answering for four hours under continuous load with no
restart and no error; throughput did not decay (`last` ≈ `p50` on both lanes). The acceptance rate over
the interval is measured on single attempts cycling the six tasks, so it is not the arm protocol's 4
repeats per task and is not directly comparable to §4 — the composition differs by construction.

Two things the interval says that the arms could not. First, **a 4-attempt task score is not stable**:
num-half-even was 3/4 on GPU1 in the arm and 0/5 across the interval, Basalt's eng06 was 2/4 in the arm
and 4/5 here — same task, same grader, same frozen configs, so 1-2 attempt differences are noise and
must not drive a routing or promotion decision alone. Second, **swap churn is the host cost of running
both lanes**: pswpout +10.6M pages and pswpin +6.3M over four hours (~41 GB out, ~24 GB back in),
MemAvailable 46.6 GB -> 26.3 GB floor, swap-free touching 1.8 GB before recovering. Nothing failed, but
a 61 GB host with a 41 GB BF16 engram mmap has little headroom — that is K5 amplified, and the argument
for the Q8 engram (I/O) or more RAM, not for a timeout or a guard change.

### N10. Recommended configuration

**Primary worker lane (GPU0, Basalt, unchanged configuration, effort `high`, budget 16384):** 16/24,
8/8 holdout, 203 accepted tasks/hour, zero truncations. Fastest qualified lane and the more productive
one; **both lanes solved the holdout 8/8**, so the holdout separates throughput, not knowledge.

**Specialist lane (GPU1, GSQ-RCO IQ3_S + Pi-Agent v3.0 s1.0 on the patched MTP head, depth 2, xhigh):**
19/24 (highest measured) and the right lane for exact numeric and multi-file work.

| task | route to | why |
|---|---|---|
| eng05-fix | Basalt (4/4, 2.2 s vs 3.1 s) | equal acceptance, 1.4x faster |
| eng05-fresh | GPU1 v3 (3/4 vs 2/4) | acceptance |
| eng06-analyser | Basalt (2/4); base model without adapter 2/2 at high/32768 | the adapter costs this task |
| num-half-even | GPU1 v3 (3/4 vs 1/4) | acceptance |
| serialize-contract | GPU1 v3 (4/4) | acceptance |
| longctx-retrieval | either (4/4 both) | — |
| holdout statistics/concurrency | either (8/8 both); Basalt for throughput | 514 vs 173 accepted/h |

Do **not** promote: Pi-Agent v4.0 (16/24, +30 % tokens per accepted task), any reduced LoRA scale, or
Q8 engram on memory grounds.

### N11. Invalidated records and integrity findings

1. **Hidden suites absent from a fresh checkout.** The first exp-31 run and four Basalt arms graded
   ENG05/ENG06 as `rejected` by infrastructure refusal, not model failure. Restored from
   `origin/baseline/base-gsq-001` (11/11 files `OK`), graders smoke-tested (28/28, 11/11), records
   quarantined in `experiments/invalid/`. `report.py` now separates grader refusal from model failure.
2. **A stale `.sha256.nocache` made the "recompute" path return cached bytes.** The Q8 engram was
   refused (`hash 3b6a318f… does not match 537fac73…`) although the file is correct: two sidecars
   carried a wrong digest. `runner.file_sha256(use_cache=False)` now truly bypasses both sidecars.
3. **Grader digest drift** refused a holdout arm after the grader was edited; the manifest is only
   authoritative when re-recorded and the self-test re-run, which is what happened.

### N12. Remaining production blockers

1. **QwenGuard routes the wrong lane.** `qwenguard-gpu0` forwards `:19097 -> :18997` while Basalt
   serves `:19297`; `qwenguard-gpu1` forwards `:19098 -> :18999`. Every measurement here was taken on
   the direct lane ports, so promotion through the guards would change the measured path and its
   context limit (issue #51).
2. **The handover guard is bound to the previous lane generation and a stale record.** PR #68 makes the
   binding data-driven and adds `BASE-GSQ-002` as a proposal; activation still needs launch/rollback/
   verify for 002, a fresh post-run acceptance, a new release record carrying `baseline_binding`, an
   `ACTIVE` change with owner acknowledgement, and the gates below resolved.
3. **Engine revision:** our llama.cpp is `1.1.0-dev commit 72a780e` (2026-12-04); upstream is `b13098`.
   No acceptance evidence exists for a newer build, and the Pi-Agent publisher's numbers assume one.
4. **The patched foundation is not the installed one.** Promotion means serving
   `models/gsq-iq3-mtp-patched/` (rollback: keep the unpatched file, which is untouched).
5. **Hidden suites are not in a fresh checkout**, so ENG05/ENG06 silently grade as rejected until they
   are restored from `origin/baseline/base-gsq-001`.

## O. MacBook Air M3 16 GB — Magnitude 0.3.24 qualification (2026-12-09)

Independent, parallel to the dual-5090 lane. Host `Mac15,12`, Apple M3, 16 GB unified, macOS 27.2.1.
Engine `@magnitudedev/cli@0.3.24` (rev 95), CLI-only install in `~/.magnitude/cli/0.3.24`, pinned;
artifact `magnitude-cli-only-darwin-arm64.tar.gz` sha256 `6cd91f26…`, installer verified checksum and
Apple signatures before install. No OS Python, Homebrew, LaunchDaemon or second gateway was touched.

Baseline preserved: `keXjos/Qwen3.8-9B-mlx-4Bit` rev `3833d022…` on mlx 0.32.5 / mlx-lm 0.32.2,
Python 3.12.16, `:10240`, `--max-tokens 4096 --temp 0 --prompt-cache-size 4 --chat-template-args
{"enable_thinking": false}`. It was stopped for each comparison and restored with byte-identical argv.

Arm A (dense 9B, `Qwen3.8-9B-Q4_K_M`, file sha256 `df13d660…`, rev `760121cd…`, reasoning none):
decode 20.1–23.8 t/s vs MLX 31.1–31.5; verified retrieval at 39,368 prompt tokens on both; prefill
NOT QUALIFIED as a speed comparison (shared-prefix ladder, cache reuse unrecorded): Magnitude
204/179/150/198/118 t/s and MLX 149/152/136/107/99 t/s at 2.5/5/9.8/19.7/39.4 k tokens, MLX cooled at
the first four rungs and hot at 39.4 k; 4/5 semantic on both with the same
failure (character reversal); coding and JSON probes pass on both; 3/3 Hermes engineering tasks accepted,
52.7 accepted tasks/h vs MLX 68.3, 64,631 tokens/task vs 56,450; footprint 5,847 MB vs 6,619 MB.

Sustained 600 s: 11.3 s → 18.0 s per identical request (wall +59 %, throughput ≈ −37 %), no firmware thermal warning, RSS and swap flat.
Reasoning: `reasoning_effort: none|high` is exposed and kept out of `content`, but reasoning tokens are
charged to `max_tokens`; `high` with `max_tokens: 64` returned empty content. The MLX thinking-budget trap
is therefore not resolved, only made switchable. Use `none` for agent turns, `high` with ≥1024 tokens.

Arm B (`Qwen4-35B-A3B` NVFP4, rev `8cc98e98…`, 45.58 GB package, PLE table streamed from shard 2 at ~2 KB/token):
44 GB on disk, 15 GB free while running, footprint 7,524 MB, decode 6.3 t/s without drafter (DFlash2
costs 37 % on this host and is not used), 5/5 semantic, 4 k retrieval pass, one Hermes task accepted in
1,093 s → 3.3 accepted tasks/h. Batch/background worker only; not promoted. 262 k advertised context not
attempted; the "64 k" rung is 39,368 actual tokens and already drove free pages to 78 MB on the 9B arm. Full report:
`docs/macbook-air-magnitude-qualification-20261209.md`.
