# Dual-RTX-5090 real-world A/B qualification — final record, 2026-12-07

Mission window: 02:35–12:00 ET. Every number below is measured on this host; none is inferred
from a model card, a config file or a prior report. Raw evidence is in `results/`, `telemetry/`
and `fixtures/`.

**Outcome: neither configuration is QUALIFIED. Both are SPECIALIZED WORKER ONLY.**
The endurance gate fails on three criteria, each with an identified cause. This is recorded as a
failure, not reconciled away.

---

## 1. Exact identities

Read from the live process command line, `/props`, and `systemctl --user show` — not assumed.
Full record with byte sizes and cgroup limits: `baseline_manifest.json`.

| | **A** | **B** |
|---|---|---|
| alias | `qwen4-iq4xs-q8engram-gpu0-qualification` | `gsq-iq3s-candidate` |
| model | `Qwen4-35B-A3B-UD-IQ4_XS` | `Qwen4-35B-A3B-GSQ-RCO-IQ3_S` |
| engram (`--ple`) | `UD-Q8_K_XL` shard 2 | `ngram-BF16` (40.96 GB) |
| mmproj | F16 | BF16 |
| ctx | 131,072 | 262,144 |
| KV / attn | f16/f16, flash-attn on | f16/f16, flash-attn on |
| batch / ubatch | 2048 / 512 | 2048 / 512 |
| speculation | none | **MTP depth 2** |
| `--reasoning-effort` (server) | `high` | `xhigh` |
| per-request effort used in tests | `xhigh` (both) | `xhigh` (both) |
| offload | `-ot per_layer_token_embd=CPU` | none |
| runtime | `b1-72a780e` (`72a780e6a`) | `b1-72a780e` (`72a780e6a`) |
| GPU | 0 — PCIe Gen5 **x8** | 1 — PCIe Gen5 **x4** |
| unit | `qwen4-lane-gpu0.service` | `gsq-iq3s-262144.service` |
| storage | SATA `/mnt/llm` (90 % full) | NVMe `/home/joe/models` |
| VRAM resident | 23,942 MiB | 24,830 MiB |

Verified artifact sha256 (`results/artifact_hashes.txt`):

```
A foundation 513d029c8c267ee07c9d6742dd9958629bb73d4046604524ce3a6734b813120c   == recorded
A mmproj     3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6   == recorded
A engram     537fac733dd303202d4d13e517fd27eb0726b4e6452a45ae6540fa5db067ba0e   == recorded
B model      8f6eca998b30c253110c9916abcdc6d3ce659e771036feed1d918c92e92beb6e   == HF LFS oid
B ngram      7acac59cc1bc60d702b85cb99bee81f9912a011b91e6051f836af5d45f70ad49   == HF LFS oid
B mmproj     93d26db1c905ea7fe0635cd85ff7622c477b94dc5d6fbe3f9926a14ad123d69a   == HF LFS oid
runtime      3c95726a12706a756a2729e90f311b486b0fcfcd6f0883860c34e5157b98c5e4   == recorded
```

**Provenance — corrected.** An earlier revision of this report claimed A's engram fingerprint
matched no file on disk (`956c19e0…`). **That was wrong and is retracted.** Re-measurement gives
`537fac733dd303…`, which equals both the project's recorded fingerprint and the HuggingFace LFS oid
for `UD-Q8_K_XL-…-00002-of-00002.gguf`; the inode's `ctime` is unchanged since creation, so the file
never changed. The error was a single unreliable hash reading that I published without cross-checking
upstream — the exact failure mode the mission asks me to avoid.

One genuine, lower-severity provenance question remains: A's **foundation** file matches the
project's recorded fingerprint `513d029c…` but **not** the oid currently published at that path on
unsloth `main` (`9ac1d6d2…`, identical size). That is revision drift between our download and current
upstream HEAD, not corruption. Resolving it needs the exact upstream revision SHA we downloaded from.

Template reported by `/props`: `chat_format=Content-only`, `reasoning_format=none`, yet
`reasoning_content` **is** populated on the wire and preserved across turns.

## 2. Initial versus optimized configuration

Only one configuration change was made, and it was an environment correction rather than a tuning
change:

| | initial | final | effect |
|---|---|---|---|
| A's execution context | Hermes worker scope, `memory.max = 4 GiB` | `qwen4-lane-gpu0.service`, uncapped | swap 21.08 → 17.1 GB |
| A's arguments | unchanged | unchanged | — |
| B | unchanged | unchanged | — |

The measured cost of the 4 GiB cap was **not** throughput. Single-variable, identical request:

| condition | prefill tok/s | decode tok/s |
|---|---:|---:|
| capped | 8,341 | 186.1 |
| uncapped | 6,478 | 189.2 |

The prefill dip is cold page cache after reload. The cap's real cost was memory pressure:
`memory.events max 184,791`, `MemorySwapCurrent 6.1 GB`, peak pinned at 4.295 GB. Recorded as an
environment fix, **not** as a performance win.

## 3. First-pass and final accuracy

Frozen suite `suite_v2.json`, sha256 `9c77afb8…` (verified equal to the ledger's recorded hash).
16 deterministic cases + 1 rubric case (`e1_accept_timeout`, excluded from every denominator and
reported separately). Budget: per-case declared `max_tokens` else 16384; no reasoning cap.

Single concurrent A/B:

| | A | B |
|---|---:|---:|
| deterministic cases | 15/16 | **16/16** |
| completion tokens | 29,372 | 26,211 |
| wall | 183.4 s | 151.4 s |
| tasks / hour | 294.4 | 380.5 |
| tokens per accepted task | 1,958 | 1,638 |

Endurance, 4.47 h, 82 (A) and 95 (B) complete repetitions:

| | A | B |
|---|---:|---:|
| graded tasks | 1,312 | 1,520 |
| **first-pass accuracy, as specified** | **94.89 %** | **95.66 %** |
| accuracy excluding the instrument-defective `a1_exact` | 96.50 % | **97.54 %** |
| tasks / hour | 319.5 | **366.8** |
| tokens per accepted task | 1,798 | **1,635** |
| decode median | 196.8 tok/s | **237.2 tok/s** |
| prefill median | **1,481 tok/s** | 1,238 tok/s |
| TTFT median | **78 ms** | 95 ms |
| tool-call reliability | 82/82 = 100 % | 95/95 = 100 % |
| vision | 82/82 = 100 % | 95/95 = 100 % |
| 123 K retrieval (3-needle) | 82/82 = 100 % | 95/95 = 100 % |
| 123 K 5-needle | 82/82 = 100 % | 95/95 = 100 % |

B is **+14.8 % accepted tasks/hour** and **−9.1 % tokens per accepted task**.

Per-case differences, endurance:

| case | A | B | reading |
|---|---|---|---|
| `a1_exact` | 58/82 (70.7 %) | 64/95 (67.4 %) | instrument defect, both — §5 |
| `c4_merge_intervals` | 62/82 (75.6 %) | 80/95 (84.2 %) | **real**: adjacency-merging clause missed |
| `h1_ledger_parse` | 67/82 (81.7 %; 83.8 % excluding 2 truncated) | 83/95 (87.4 %) | **real**: `COUNT`, missing sections, format slips |
| `c3_parse_ts_ns` | 79/82 | 90/95 | real, both minor |
| `c2_frame_split` | 81/82 | 93/95 | real, both minor |
| everything else | 82/82 | 95/95 | clean |

## 4. The prior verdict was wrong — correction

The existing record attributed the candidate's 16/17 to a "`COUNT` derived-field handling"
regression and treated it as GSQ-specific, from **one paired run**. Repetition inverts it and shows
the case is flaky on both models:

| observation | A (IQ4_XS) | B (GSQ) |
|---|---|---|
| first A/B | 9/10 fail | 10/10 |
| targeted repeats | 10,10,10,**7**/10 | 10/10 ×5 |
| crossover | 9/10 | 10/10 |
| prior record | 10/10 | 9/10 fail |
| endurance | 67/82 (81.7 %) | 83/95 (87.4 %) |

A's specific failure mode is `KeyError: ''` (empty/default section never initialised). The
endurance data shows the dominant real failure is `COUNT` returning 3 where the spec requires 2 —
which **is** the symptom the prior record described, but it is shared, not candidate-specific.

## 5. `a1_exact`: the ledger's "~96 % non-determinism" was budget truncation

Under the frozen 12,000-token budget the model often emits no answer at all:

| | truncations / attempts | wrong integers | correct |
|---|---:|---:|---:|
| A | 20 / 82 (24.4 %) | 4 | 58 |
| B | 24 / 95 (25.3 %) | 7 | 64 |

Controlled escalation, one variable (`max_tokens`):

| budget | A | B |
|---|---|---|
| 12,000 | 20/82 truncate | 24/95 truncate |
| 16,384 | 1/2 truncate (ct 16,384) | 0/2 |
| 24,576 | **0/2**, ct 9,648 / 11,755 | **0/2**, ct 3,747 / 12,251 |

Reasoning length is bimodal: short (~2–7 K) or a heavy tail at 11–16 K+. A 12,000 cap sits on the
shoulder of that distribution, and 16,384 is *still* marginal — B's longest natural completion at
24,576 was **15,548 tokens**. This is the third correction to this fixture's budget
(1,200 → 12,000 → ≥24,576) and the 12,000 setting also violates the mission's own 16,384-token floor.

**Direct measurement at an adequate budget (24,576), 8 repetitions per lane, every run a natural
stop with zero truncation:**

| | result | completion-token range |
|---|---|---|
| A | **7/8** (one confident wrong integer: 142857 vs 142879) | 702 – 6,647 |
| B | **8/8** | 2,680 – 15,548 |

**Pooled over every adequate-budget observation (n=20 each, zero truncations):**

| case | A | B |
|---|---:|---:|
| `a1_exact` | 18/20 (90.0 %) | **20/20 (100 %)** |
| `a2` + `h1` + `h2` at adequate budget | **35/36 (97.2 %)** | 33/36 (91.7 %) |

The two models trade cases rather than one dominating: B is cleaner on exact combinatorics, A on the
ledger/window reductions. Both are too small to rank firmly, and the earlier "wrong-integer rate
4.9 % vs 7.4 %" derived from truncated endurance runs is superseded. What is unambiguous is the
operating rule: **exact arithmetic is computed by deterministic code, not asserted by the model.**

**Completion budget is the single most common proximate cause of apparent model failure in this
mission** — it appeared three separate times: `a1_exact` at the frozen 12,000; `h1` under the
verification instruction at 8,000; and `a1` still truncating at the mission's own 16,384 floor.

## 6. GPU crossover — PCIe is not the confounder

Both configs were reloaded onto the opposite GPU (20 s) and re-run on the same 15-case subset.

| condition | decode median | prefill median |
|---|---:|---:|
| A on GPU0 (x8) native | 194.7 | 1,227 |
| A on GPU1 (x4) cross | 193.0 | 1,170 |
| B on GPU1 (x4) native | 228.6 | 1,229 |
| B on GPU0 (x8) cross | 230.5 | 1,262 |

- Same model across links: **A −0.9 %, B +0.8 %** decode, prefill within ±5 %.
- Same GPU across models: **B +18.4 % on both links**, identical on x8 and x4.

Conclusion: **Gen5 x8 vs x4 has no measurable effect** on steady-state decode or prefill for a fully
VRAM-resident model on this host. All model differences are model/speculation-attributable.
The only link-sensitive operation observed is model load: 55.7 s (A, SATA, x8) vs 19.7 s
(B, NVMe, x4) — storage, not PCIe.

## 7. Endurance — gate status (the mission's binding criterion)

Criteria are the reviewer's verbatim intent from issue #25 comment 7450623999. Window 4.47 h,
135 telemetry samples, max sample gap 2.0 min.

| criterion | A | B |
|---|---|---|
| ≥4 h continuous, both lanes serving | **PASS** (0 non-200 samples) | **PASS** (0 non-200) |
| ≥20 independently graded tasks | **PASS** (1,312) | **PASS** (1,520) |
| ≥100 inference requests | **PASS** (1,394) | **PASS** (1,615) |
| ≥90 % pass per lane | **PASS** (94.89 %) | **PASS** (95.66 %) |
| no silent truncation | **FAIL** — 22, all `a1_exact` at cap | **FAIL** — 24, all `a1_exact` |
| every self-reported completion true | **FAIL** — 45 false completions | **FAIL** — 42 |
| GPU memory drift ≤1 GiB (30-min windows) | **PASS** (+0 MiB; 24,224 → 24,224) | **PASS** (+0; 25,238 → 25,238) |
| swap growth ≤1 GiB | **FAIL** host-wide (+1.13 GB); **PASS** per-lane (peak 934 MiB) | **FAIL** host-wide; **exceeds at peak** per-lane (2.5 GiB, settles 1 GiB) — §19 |
| restart ≤60 s with pinned fingerprint | **PASS** (55.7 s, `b1-72a780e`) | **PASS** (19.7 s) |
| telemetry ≤5 min | **PASS** (max 2.0 min) | **PASS** |

**Gate result: FAIL for both configurations, on 3 of 10 criteria.** Neither is promoted.

Resource envelope over the whole run: VRAM flat (A 23,942–24,230 MiB, B 24,830–25,244 MiB),
host RAM available never below 36 GB, swap 21–22 GB of 63 GB, GPU temps A median 58 °C / max 67 °C,
B median 62 °C / max 70 °C, package power A median 290 W / max 509.5 W, B median 287 W / max 481 W.
Both lanes stayed at or below ~291 W sustained; the >480 W samples are brief transients.

## 8. Cause of every material failure

| # | failure | cause | evidence |
|---|---|---|---|
| 1 | `a1_exact` no answer | **D + L** insufficient completion budget / fixture | truncates at exactly the 12,000 cap; 0/2 at 24,576 |
| 2 | `a1_exact` wrong integer | **A** fundamental capability | at adequate budget 1/8 wrong (142857 vs 142879); endurance also produced 142894, 142880, 142753. Both models ~87–100 %, unranked at n=8 |
| 3 | `c4_merge_intervals` (A 24 %, B 16 %) | **A** capability, spec-precision | returns `[(1,2),(3,4)]` for input that must merge to `[(1,4)]` — adjacency clause ignored |
| 4 | `h1_ledger_parse` (A 18 %, B 13 %) | **A** capability | `COUNT: 3` vs required 2; `KeyError: ''` on empty section |
| 5 | `c3_parse_ts_ns`, `c2_frame_split`, `c8` rare | **A** capability, long tail | deterministic grader, real mismatches |
| 6 | swap +1.13 GB over 4.47 h | **J** memory placement / host pressure | two engram tables + SATA-backed A lane |
| 7 | B decode collapse on UTF-8 | **I** runtime/speculation interaction — **resolved: caused by MTP** | §9, MTP on/off control |
| 8 | GPU0 lane under 4 GiB cgroup | **J** + tooling | inherited from launching Hermes worker scope |
| 9 | ~~A engram hash unreconcilable~~ | **retracted — my measurement error; engram matches upstream** | §1 |

Rejected hypotheses, with the measurement that refuted them:

- *"GSQ-specific `COUNT` regression"* — refuted; the case fails on the incumbent too.
- *"PCIe x4 explains GPU1's behaviour"* — refuted by crossover (±1 %).
- *"The 4 GiB cgroup caused the GPU0 prefill deficit"* — refuted; uncapped prefill was not higher.
- *"`a1_exact` failure is non-determinism"* — refuted; it is deterministic cap exhaustion.
- *"`rw2_delta_report` is a model failure"* — refuted; it was my ambiguous spec (§10).
- *"MTP breaks UTF-8 output"* — refuted as a correctness failure; 12/12 assertions pass with MTP on.
  It is a **throughput** penalty only, and only on multibyte output (−42 %).

## 9. UTF-8 integrity passes; MTP helps ASCII ~28 % and costs ~42 % on multibyte

`utf8_suite.json` sha256 `33fa9bbe…`, 11 assertions: **A 3/3 cases, B 3/3 cases, both 12/12
assertions.** MTP depth 2 on `build-sm120` does **not** reproduce the historical `utf8_truncate`
defect (which was a `build-mtp` binary fault, failing 0/6 *with speculation disabled*). That
historical block is closed for this runtime.

B's decode on multibyte-heavy generation is much slower than A's, reproducibly. This was resolved
with a single-variable control — the **same model, same GPU, same prompts and context**, MTP on
versus off (three trials each):

| task class | MTP depth 2 | MTP off | effect |
|---|---:|---:|---:|
| **multibyte** (`u1_utf8_truncate`) | 101.1 / 126.0 / 94.3 tok/s | 182.2 / 179.9 / 187.8 tok/s | **−42 %** |
| **ASCII code** (`c1,c4,c5,c7,h2`) | 241 tok/s (mean) | 188 tok/s (mean) | **+28 %** |

Correctness is identical in both arms (12/12 multibyte assertions, and the ASCII subset unchanged
apart from the pre-existing `c4` adjacency failure). So the effect is purely throughput, and it is
**task-dependent in opposite directions**:

- MTP depth 2 pays off on ASCII/code generation (+28 %) — which is why it wins every engineering
  case in §3.
- MTP depth 2 is actively harmful on multibyte-dense output (−42 %), because the draft head predicts
  rare multibyte tokens poorly; the reported acceptance ratio stays in its normal 0.58–0.70 band and
  therefore does **not** reveal the problem.

Operational consequence: MTP is not a property of the model, it is a property of the workload.
Enable it for code/English engineering; disable it for CJK/emoji/Unicode-heavy output.
HOLD-06 is closed with this cause.

## 10. Real-world Flow42 / NinjaScript workload

Fixture built from the actual open defects in `ninjatrader-forensics` PR #39 (head `124cbc02`) and
PR #40 (head `032f577d`), read-only. Nine tasks, 31 assertions, every one proven satisfiable by a
reference implementation before use. Domains: bar-time pairing, delta-distinctness reporting,
time-weighted average liquidity, aggressor classification, NinjaScript sibling-read guard,
Level II book reconstruction, historical-vs-replay provenance, queue reliability, ns timestamp
alignment.

| fixture | A | B |
|---|---|---|
| v1 (`afef6b76…`) single rep | 8/9 cases, 30/31 assertions | 7/9, 28/31 |
| **v2 (`bb976fab…`) 3 reps each** | **27/27 cases, 93/93 assertions** | **27/27 cases, 93/93 assertions** |

The v1 failures were **my** defect, not the models': `rw2_delta_report` left the empty-input
`constant_offset_possible` value ambiguous, and both models reasonably chose `False` against my
vacuous `True`. v2 states the edge case explicitly and changes **no test and no expected value**.
`rw9_align_ns` (B, v1) did not recur in 3 v2 repetitions.

B runs the same block roughly 2× faster (34.8 s vs 75.0 s per rep).

## 11. Throughput, latency and the largest productivity lever

| | A | B |
|---|---:|---:|
| decode median (endurance) | 196.8 tok/s | 237.2 tok/s |
| prefill median (endurance) | 1,481 tok/s | 1,238 tok/s |
| TTFT median (cold prefill) | 78 ms | 95 ms |
| 126,943-token prefill | 15.1 s @ 8,540 tok/s | — |
| 255,097-token prefill | — | 41.8 s @ 6,133 tok/s |

**Maximum demonstrated context capacity: A 126,943 tokens (96.9 % of 131,072);
B 255,097 tokens (97.3 % of 262,144).** Both retrieved a unique needle placed at 97 % depth and
echoed it exactly.

Prompt caching is the single largest lever found, and it is model-independent:

| | cold TTFT | cached TTFT | improvement |
|---|---:|---:|---:|
| A (23,428-token context) | 2,460 ms | 104 ms | **23.7×** |
| B (23,428-token context) | 3,002 ms | 131 ms | **22.9×** |

All A/B figures in this record were measured with `cache_prompt=false`, so the comparison is cold
and fair. Any agentic deployment should enable caching; the two lanes behave equivalently.

## 12. Recommendations

**Placement is throughput-neutral, and that is measured, not assumed.** The crossover shows decode
and prefill are independent of Gen5 x8 vs x4 (±1 %, §6). So there is no performance argument for
putting either model on a particular GPU. The only GPU-linked difference found is *load time*, and
that is storage-bound: 19.7 s for B (NVMe) versus 55.7 s for A (SATA). Placement should therefore be
decided by restart headroom, not bandwidth.

- **Primary engineering worker → Model B** (`GSQ-RCO IQ3_S` + BF16 n-gram, ctx 262,144).
  Best throughput (+14.8 % accepted tasks/hour), best accuracy on non-defective cases (97.54 %),
  largest context (255 K demonstrated), fastest restart (19.7 s). Keep it on **GPU1/NVMe**.
- **Secondary → Model A** (`UD-IQ4_XS` + Q8 engram, ctx 131,072), **GPU0**. Two measured reasons:
  it holds 197–202 tok/s on multibyte-dense output where B with MTP collapses to ~107, and it is the
  verified rollback incumbent. Its 55.7 s restart is inside the 60 s gate but has little margin —
  **moving A's artifacts off SATA `/mnt/llm` to NVMe is the single cheapest reliability fix available.**
- **MTP is conditional, not default.** Same model, same GPU: +28 % on ASCII/code, −42 % on
  multibyte. Any lane emitting non-ASCII text should run without `--spec-type draft-mtp`
  (`configs/lane-B-nomtp.sh`). This is the most actionable configuration finding of the mission.
- **KV cache stays f16.** q8_0 is 2.9 % slower overall and 27 % slower at 123 K, buying 1.36 GiB that
  is not needed (§17).
- **Both: SPECIALIZED WORKER ONLY.** Neither is promoted; the endurance gate fails on three criteria
  (§7). Mandatory operating rules: deterministic code computes every exact arithmetic/aggregation
  result — neither model is reliable enough to assert an exact integer, and **this cannot be fixed by
  prompting** (§16); `a1`-class tasks get ≥24,576 completion tokens because 16,384 still truncates;
  `cache_prompt=true` for multi-turn, which is a ~23× TTFT improvement; treat any claimed completion
  as unverified until an executable check passes.
- **Do not force both GPUs onto one configuration.** A's multibyte advantage and B's ASCII advantage
  are both measured, and MTP should be switched per workload rather than per machine.

## 13. Reproduce

```
configs/lane-A.sh 0 18997                 # Model A on GPU0
configs/lane-B.sh 1 18999 262144          # Model B on GPU1, MTP depth 2
runners/suite_runner.py --port 18997 --model qwen4-iq4xs-q8engram-gpu0-qualification \
    --label A --out ab_A.jsonl
runners/rw_runner.py  --port 18999 --model gsq-iq3s-candidate \
    --suite fixtures/realworld_suite_v2.json --label B-rw --out rw_B.jsonl
runners/ctx_capacity.py 18999 gsq-iq3s-candidate 255000 B3-COBALT-8821 ctx.jsonl
runners/telemetry.py telemetry.csv 120 <end_epoch>
```

Rollback to the pre-mission state: start `qwen4-lane-gpu0.service` and
`gsq-iq3s-262144.service` (both unchanged), or run
`qwen4-p0-20261206/converter/lane-gpu0-incumbent.sh` directly.
**`lane-gpu0-ROLLBACK.sh` is misnamed — its contents are the GPU1 launch** (HOLD-05).

## 14. Unresolved defects and HOLDs

See `reports/HOLD_REGISTER.md`. Highest operational impact first: HOLD-03 (worker-scope 4 GiB
inheritance), HOLD-02 (`a1` budget), HOLD-01 (A exactness boundary),
HOLD-06 (B multibyte decode), HOLD-04 (absent research jobs), HOLD-05 (misnamed rollback).

## 15. Frontier reconciliation

The two scheduled jobs named in the directive — "Daily LLM Frontier Review" and "Qwen4 LoRA
Intelligence" — **do not exist** in either profile's cron store (HOLD-04). 10 jobs exist in
`hermes-supervisor`; none matches. The equivalent reconciliation was performed by hand: upstream
llama.cpp has pre-releases through `b13043` (2026-12-07 04:43Z) while the qualified runtime is the
pinned fork build `72a780e` / `b1-72a780e`.

**No new experiment is warranted.** No newly published model or engine release addresses any
demonstrated failure above: items 1–5 are model-capability or instrument limits, item 6 is host
memory, item 7 is an unresolved speculation interaction. Deferred opportunity recorded: evaluate
`b13039`–`b13043` only in a future mission, because changing engine mid-qualification would
invalidate every number here.


## 16. Can false completions be prompted away? No — and it costs tokens

`c4_merge_intervals` and `h1_ledger_parse` are the dominant false-completion sources (33 of A's 45).
A smaller 8-repetition pilot preceded this on `c4` alone (artifacts kept as
`fixtures/c4_speccheck_variant.json`, sha256 `b5fe0d61…`, and
`results/c4_speccheck_8reps.jsonl`) and is **superseded** by the adequately powered run below.
It reported A 7/8 → 8/8 and B 8/8 → 8/8; at n=8 that difference is indistinguishable from noise
against the endurance rate, which is why the larger experiment follows.

Two controlled experiments against an added system instruction ("check your implementation against
EVERY clause … then output only the code"), same prompt, same sampling, same cases.

**Experiment 1 — frozen budgets, 20 reps per arm per lane (160 requests total).**

| case | model | plain | verify | delta | z |
|---|---|---:|---:|---:|---:|
| `c4` | A | 16/20 | 14/20 | −10.0 pp | −0.73 |
| `c4` | B | 14/20 | 17/20 | +15.0 pp | +1.14 |
| `h1` | A | 18/20 | 14/20 | −20.0 pp | −1.58 |
| `h1` | B | 18/20 | 16/20 | −10.0 pp | −0.89 |
| **pooled** | **both** | **66/80 (82.5 %)** | **61/80 (76.2 %)** | **−6.2 pp** | **−0.98** |

No significant improvement; the pooled point estimate is *worse*. Investigating why exposed the real
mechanism: **all 7 truncations were the verify arm on `h1`**, whose completion usage reached its
8,000 cap (p90 = 7,947). The instruction made the model reason longer, not better.

**Experiment 2 — matched adequate budget (16,000), 12 reps per arm per lane, zero truncations.**

| model | plain | verify | reasoning length |
|---|---:|---:|---|
| A | 10/12 | 10/12 | max completion 7,791 → 9,364 tok |
| B | 10/12 | 10/12 | max completion 5,993 → **10,272** tok |

**Identical pass rates. The instruction buys nothing and costs 20–70 % more reasoning tokens.**

Conclusion, and it is the operationally important one: **false completions are not a prompting
problem.** Telling the model to check every clause does not make it check; it only makes it think
longer. The gate clause "every self-reported completion is true" therefore cannot be satisfied by
instruction — it must be satisfied by external executable verification on every accepted artifact.
This is a bounded, adequately powered negative result, not an underpowered one: 160 + 96 requests.

## 17. KV cache precision — q8_0 rejected, f16 stands

Single variable on Model A (`--cache-type-k/v` only), same 15-case subset as the crossover baseline:

| | f16 (current) | q8_0 | delta |
|---|---:|---:|---:|
| VRAM resident | 24,082 MiB | 22,724 MiB | **−1,358 MiB** |
| decode median | 194.7 tok/s | 189.0 tok/s | **−2.9 %** |
| decode at 123 K context | 163.1 / 165.8 tok/s | 118.7 / 120.0 tok/s | **−27.3 / −27.6 %** |
| prefill median | 1,227 tok/s | 1,167 tok/s | −4.9 % |
| quality, 15 cases | 14/15 | 15/15 | not separable (the f16 miss was the stochastic `h1`) |

**Rejected.** q8_0 KV is slower everywhere and severely slower at long context, where dequantisation
cost exceeds the bandwidth saved on this hardware. The 1.36 GiB it frees is not needed: A already
runs at 24.1 GB of a 32.6 GB card with 126,943 tokens of demonstrated context. f16 KV restored and
verified (23,942 MiB, alias `qwen4-iq4xs-q8engram-gpu0-qualification`).

## 18. The recommended operating bundle, validated end-to-end

The recommendation in §12 was validated as a *bundle* rather than case by case: Model B with MTP
depth 2, `cache_prompt=true`, `a1`/`a2` at 24,576 and `h1`/`h2` at 16,384, everything else at the
default 16,384.

| result | value |
|---|---:|
| cases passed | **13/14** |
| truncations | **0** |
| decode median | 242.8 tok/s |
| TTFT median (cached) | ~95 ms |
| total wall | 133.0 s |

The single failure was `c2_frame_split` (2/4 assertions) — a genuine stochastic miss, consistent
with its 93/95 endurance rate. Nothing about enabling prompt caching degraded correctness.

An earlier attempt at this same check returned 9/14 and was **discarded as my own bug**: the ad-hoc
script did not decode the suite's `__b64__` byte arguments, so the byte-oriented cases received
dicts instead of `bytes`. The validated runner in `runners/suite_runner.py` does decode them. This is
recorded because the difference between "caching broke correctness" and "my grader was wrong" is
exactly the kind of conclusion that must not be reported on the first number that appears.

## 19. The swap gate failure, attributed precisely

The gate measures swap growth host-wide against a 1 GiB bound, and it failed at **+1.13 GB**. Per-cgroup
attribution shows that number is not attributable to the lanes:

| | swap current | swap peak cgroup | `memory.events` |
|---|---:|---:|---|
| GPU0 lane (A) | 747 MiB | 934 MiB | max 0, oom_kill 0 |
| GPU1 lane (B) | 1,024 MiB | **2,514 MiB** | max 0, oom_kill 0 |

Neither lane registered a single memory-pressure event. The host-wide figure is dominated by unrelated
services: a CPU-only Hindsight extractor model alone holds **10.7 GB** of swap, a Hindsight venv
process 1.9 GB and an STT service 1.6 GB. The lanes together account for under 2 GB.

Honest reading, which is neither a clean pass nor the original bare fail:

- On **per-lane** accounting A stays inside 1 GiB of swap throughout (peak 934 MiB) — it would pass.
- B **peaks at 2.5 GiB** and recovers to 1 GiB — it would exceed a per-lane 1 GiB bound at peak, then
  settle. The plausible driver is its 40.96 GB BF16 n-gram mmap churning under 255 K-token traffic,
  which is exactly the tradeoff that buys it the larger context.
- The host-wide metric cannot separate these, so it should not be used to judge a lane.

Recommendation: evaluate this criterion with `memory.swap.current` / `memory.swap.peak` from each
lane's cgroup, and keep host-wide swap as a separate fleet-health signal. That is a measurement fix,
not a relaxation — the lane-level numbers are stricter and more informative than the aggregate.

## 20. Governance notes

- The loaded DR100 policy bundle (profile `2062d542…`, control `a8f866a`) mandates DR100
  **single-worker v2.0** — "two physical GPUs do not provide two independent worker slots". This
  mission ran two lanes because the owner directive explicitly authorised a two-worker A/B plus
  isolated crossover reloads. The conflict is recorded rather than silently resolved. Scope
  separation: the DR100 rule governs DR100 dispatch; this work is LLM-Setup qualification.
- No INFERENCE change was made to any production lane outside this mission's two dedicated
  ports (18997/18999). No Flow42, MINI-PC, Hindsight or gateway component was touched.
- No model was downloaded, activated or promoted. No LoRA, no recurrence, no metered fallback.
- Final production promotion remains owner-only.

## 21. Evidence

Commit: `results/dual-gpu-ab-2026-12-07/` on branch `qualification/gsq-iq3s-20261207`.
Issue updates: Helminiak/LLM-Setup #36 and #25.

---

## 22. Continuous-engineering session, 2026-12-07 (afternoon) — index

This section indexes the work done after the overnight report above was published. The overnight
numbers in §1–§21 still stand except where explicitly corrected here.

| document | what it settles |
|---|---|
| `reports/OWNER_PACKAGE_20261207.md` | the consolidated checkpoint: closed defects, controls, gate status, ranked HOLDs, decisions needed |
| `reports/ENGINEERING_LEDGER_20261207.md` | three real work packages, hidden-suite graded: **both models 51/51, 100 % first-pass**; per-task token costs and why the ranking flips |
| `reports/UPSTREAM_VERIFICATION_20261207.md` | Dec 7 MTP update verified against the publisher's manifest; the IQ3_S "fingerprint drift" explained as an old build, not corruption |
| `reports/IQ3S_VS_IQ3XXS_20261207.md` | single-variable comparison at matched revision: **tie**, 31/31 both |
| `reports/LORA_V4_20261207.md` | MATLOWAI v4 verified, applied, accuracy-neutral, token savings real on one suite and noise on the other — **not adopted** |
| `reports/MAC_FEASIBILITY_20261207.md` | 16 GB M3: malformed IQ2_S artifact **and** insufficient memory — incumbent retained |
| `reports/STORAGE_MIGRATION_20261207.md` | A moved to NVMe: **3.6× faster restarts**, no throughput change |
| `reports/RESEARCH_RECONCILIATION_20261207.md` | what research input was actually available (not the ChatGPT reports) and what was verified directly |
| `reports/HOLD_REGISTER.md` | HOLD-02/03/05 closed with evidence, HOLD-07 retracted, HOLD-08 partially controlled |
| `reports/frozen_config_20261207.json` | exact frozen lane configuration and model hashes |
| `dataset/MANIFEST.json` | accepted engineering solutions, hidden suites deliberately excluded |

### Corrections to the overnight report

1. **The engram fingerprint "defect" was mine, not the model's.** A's engram hashes to
   `537fac73…`, matching both the recorded fingerprint and the upstream LFS oid. My single
   `956c19e0…` reading was unreproducible measurement error. Retracted in §1, in the HOLD list and
   on the issues.
2. **`a1_exact`'s budget was a fixture defect, not an accuracy difference.** Both models pass at
   24,576. Fixed in `fixtures/suite_v3.json` rather than by a per-run override.
3. **The `HTTP 400 Failed to tokenize prompt` was never a model problem.** `<__media_<hash>__>`
   placeholders and literal `<|im_start|>` strings from `/props` were being tokenised as control
   tokens. Fixed in the guard; both models then completed real engineering work first pass.

### Controls now in front of both lanes

`tools/qwenguard/` runs as `qwenguard-gpu0` (:19097→:18997) and `qwenguard-gpu1`
(:19098→:18999) and enforces budget allocation, payload-shape recording, truncation and
empty-response detection, and control-token neutralisation. Seven test modules, all passing.
