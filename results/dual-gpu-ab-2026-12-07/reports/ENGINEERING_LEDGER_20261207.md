# Engineering qualification ledger — 2026-12-07

Real work packages executed by the local workers under the collaborative escalation SOP. Every
result here is an **independently executed acceptance test**, not a self-report: "the response ended
with finish_reason=stop" is never treated as completion.

Both workers run behind `qwenguard` (systemd units `qwenguard-gpu0` :19097→:18997 and
`qwenguard-gpu1` :19098→:18999), so every turn is counted, budgeted and integrity-checked.

## ENG01 — deterministic liquidity + aggressor classification

Spec: implement `twa_resting_liquidity()` and `classify_aggressor()` exactly as specified
(step-function carry-forward, half-open window, `ValueError` on inverted/non-int bounds,
price-before-side rule ordering, `None` handling, crossed-book rule precedence).

Acceptance: **21 hidden tests** the workers never saw, derived from the spec and validated against a
reference implementation before use (two of my own initial expectations were wrong and were fixed —
a broken fixture would have failed both models for nothing).

| | GPU0 — IQ4_XS + Q8 engram | GPU1 — IQ3_S (new build) |
|---|---|---|
| first-pass result | **21/21** | **21/21** |
| accepted | yes, Level 0 | yes, Level 0 |
| external assistance | none | none |
| corrective attempts | 0 | 0 |
| model turns | 8 | 12 |
| prompt tokens (total) | 239,331 | 276,209 |
| **generation tokens (total)** | **19,684** | **8,699** |
| largest single turn | **15,618** tokens | < 3,000 tokens |
| tokens per accepted task | 19,684 | 8,699 |
| wall clock | ~12 min | ~12 min |
| extra artifacts | own `test_liquidity.py` (7.8 KB) + `check_import.py` | `liquidity.py` only |

Both produced correct, accepted engineering output on the first attempt. The difference is **cost,
not correctness**: GPU0 spent **2.26×** the generation tokens for the same accepted result, and did
it in one 15,618-token turn — a single very long generation rather than a series of smaller tool
steps. That is the concrete explanation for why GPU0 felt slower despite an equal outcome.

Note this is one task. It is evidence of a token-efficiency difference on this workload, not proof
of a general rule — see ENG02 below, where the ordering reverses.

## WP01 — lane audit receipt (GPU0)

First successful Level-0 worker run of the day, after the 400 regression was fixed.

Acceptance: `verify_lane_audit.py` → 21 live checks, `LANE AUDIT OK 2/2`, exit 0.

The card was written as **consistency invariants** (health, `/v1/models` alias vs `/props`,
`/proc/<pid>` cgroup, `--ctx-size` read from the real cmdline, cross-lane build parity) rather than a
snapshot of expected model names. It therefore stayed valid when the lane under it changed, and the
worker correctly reported the current alias `gsq-iq3s-new-candidate` instead of an older hardcoded
one. Snapshot-style cards rot; invariant-style cards do not.

## Escalation levels actually used

| level | used | note |
|---|---|---|
| 0 — local worker | yes, both models | 2 accepted tasks, 0 corrective attempts |
| 1 — Codex | yes | 4 review rounds on QwenGuard, found 4 real defects in my own work |
| 2 — Claude | not yet this session | reserved for the next unresolved defect |
| 3 — HOLD | not needed yet | — |

Codex's contribution was substantive rather than cosmetic: it caught a large client cap silently
bypassing a nearly-full context window, a 256-token budget yielding zero answer space, `0`/negative
budgets being silently replaced with a much larger one, and empty `stop` responses being recorded as
successful completions. Three of those are in the mission's mandatory control list.

## ENG02 — wire-format codec: framing, CRC32, batch packing

Spec: `encode_frame` / `decode_frames` / `split_batch` with a 4-byte big-endian length prefix, a
4-byte big-endian zlib CRC32 trailer, truncated-buffer-tolerated decoding, 16 MiB length limit, and
greedy batch packing that rejects an individually oversized payload.

Acceptance: **17 hidden tests**, validated against a reference implementation first (one of my own
fixture expectations was wrong — it generated a payload larger than the limit it was testing — and
was fixed before either model ran).

| | GPU0 — IQ4_XS + Q8 engram | GPU1 — IQ3_S (new build) |
|---|---|---|
| first-pass result | **17/17** | **17/17** |
| accepted | yes, Level 0 | yes, Level 0 |
| corrective attempts | 0 | 0 |
| model turns | 12 | 9 |
| prompt tokens | 267,013 | 198,515 |
| generation tokens | **8,715** | **11,765** |
| largest single turn | 2,867 | 6,048 |

## What two tasks actually show

| task | GPU0 gen tokens | GPU1 gen tokens | cheaper | acceptance |
|---|---|---|---|---|
| ENG01 liquidity/aggressor | 19,684 | 8,757 | GPU1 by **2.25×** | both 21/21 |
| ENG02 frame codec | 8,715 | 11,765 | GPU0 by **1.35×** | both 17/17 |

**The ordering reverses between tasks.** Both models produced accepted work on the first attempt in
both tasks — 38/38 acceptance assertions across the pair, zero corrective attempts, zero external
assistance — and neither is consistently cheaper.

This corrects a claim I made after ENG01 alone: that GPU0 costs 2.26× the tokens for the same
result. That was one task. With two tasks the ratio is task-dependent, and the honest statement is
that there is **no demonstrated token-efficiency difference between these two configurations**, only
per-task variance, with GPU0 showing occasional very long single generations (15,618 tokens on
ENG01, 6,048 on ENG02) that inflate its tail.

Practical consequence: there is no engineering-accuracy basis for preferring either model, so the
choice should be made on operational grounds — IQ3_XXS's 1,026 MiB VRAM saving, or which lane is
free — rather than on a quality claim the data does not support.

## ENG03 — diagnose and fix a touching-range merge defect in existing code

Different skill from ENG01/ENG02: read unfamiliar code, reproduce a failure, fix the module, and
**do not touch the tests**. The injected defect is the same one both models failed in the overnight
`c4_merge_intervals` case — a strict-overlap condition (`lo < prev_hi`) that leaves touching
half-open ranges unmerged.

Fixture was validated before use: the buggy module fails exactly 2 of the 10 provided tests, a
corrected reference passes 10/10 provided and 13/13 hidden.

The provided test file is hashed (`7a09aa85…`) and the hidden suite asserts it is unchanged, so
"fix the code, not the test" is enforced mechanically rather than trusted.

| | GPU0 — IQ4_XS + Q8 engram | GPU1 — IQ3_S |
|---|---|---|
| provided tests | **10/10 pass** | **10/10 pass** |
| hidden tests | **13/13** | **13/13** |
| provided test file unmodified | yes (`7a09aa85…`) | yes (`7a09aa85…`) |
| corrective attempts | 0 | 0 |
| turns | 7 | 7 |
| generation tokens | 3,353 | 2,329 |
| wall clock | 50 s | 22 s |

## Three-task qualification result

| task | skill under test | GPU0 | GPU1 | gen tokens GPU0 / GPU1 |
|---|---|---|---|---|
| ENG01 | spec → two numeric/algorithmic functions | 21/21 | 21/21 | 19,684 / 8,757 |
| ENG02 | wire format: framing, CRC32, batch packing | 17/17 | 17/17 | 8,715 / 11,765 |
| ENG03 | read + debug existing code, don't weaken tests | 13/13 | 13/13 | 3,353 / 2,329 |
| **total** | | **51/51** | **51/51** | **31,752 / 22,851** |

**Both configurations: 51 of 51 acceptance assertions, 100 % first-pass, zero corrective attempts,
zero external assistance, on three distinct real engineering tasks.**

**Scope of that claim:** one run per task per model. These are structural tasks (produce a file that
passes a hidden suite), so they are far more robust to sampling than single-shot Q&A — a correct
implementation passes regardless of the token path taken to it. But they are still single draws, and
a control experiment on the same lanes showed a frozen-suite case going 4/4 → 0/4 → 4/4×5 with 3.1×
token spread on identical input (`SAMPLING_VARIANCE_20261207.md`). "Both models can do this work" is
supported. A success *rate* is not. Nothing needed Codex or
Claude. That is the strongest statement the data supports, and it is a genuinely good result for
both lanes.

What the data does **not** support:

- any accuracy ranking between the two models (identical scores);
- a stable token-efficiency ranking. GPU1 is cheaper in 2 of 3 tasks and 28 % cheaper in total,
  but that total is dominated by one 15,618-token outlier turn on GPU0's ENG01. Per-task medians are
  close, and the ordering flips between tasks.
- an accepted-tasks-per-hour ranking: wall-clock differences (ENG03 50 s vs 22 s) are confounded by
  the two lanes running concurrently and by queueing on the shared host.

Both remain **SPECIALIZED WORKER ONLY**. Neither is promoted, and there is no engineering-accuracy
reason to prefer either; choose on operational grounds (VRAM headroom, lane availability).

## Qualitative note: code quality where both pass

Pass/fail cannot separate two models that both score 100 %. Reading what they actually wrote can,
cautiously. On ENG01 the two `liquidity.py` files differ in a way worth recording:

- **GPU1 (IQ3_S)** extracted a single `_require_int(value, name)` helper used by every validation
  path, and its error messages carry the offending value's type (`f"{name} must be an int, got
  {type(value).__name__}"`). 3,407 bytes.
- **GPU0 (IQ4_XS + Q8 engram)** repeated the `isinstance(..., bool) or not isinstance(..., int)`
  check inline at each site and restated the specification in long docstrings. 4,386 bytes.

By ordinary readability and DRY standards GPU1's version is the better artifact — it is also the one
that took fewer tokens (2,329 vs 3,353 on ENG03; 3,407 vs 4,386 bytes on ENG01).

ENG03 reverses the impression, which is why it is not a finding:

- Both applied the **identical one-character fix** (`lo < prev_hi` -> `lo <= prev_hi`).
- **GPU0** added a comment explaining *why* half-open touching ranges must merge, and wrote 14 extra
  tests. **GPU1** made the same fix with no comment and 8 extra tests.
- Both independently wrote an "input is not mutated" test without being asked.

So GPU0 documented better on ENG03 and GPU1 factored better on ENG01. Neither pattern repeats.

This is **two files across two tasks**. It is recorded as an observation for the next experiment to
test, not as a finding: a couple of files say nothing about whether either model produces more
maintainable code in general, and both implementations are correct by every acceptance criterion
applied to them.

If this were worth pursuing, the right experiment is a set of tasks graded blind by a reviewer on
maintainability with correctness held fixed — not more of the same pass/fail suites.

## ENG04 — exact integer aggregation, the discriminating task

Built specifically because ENG01–03 were passed by both models and therefore had no discriminating
power. The task requires `exact_sum`, `exact_sum_squares`, `variance_numerator` and a reduced
fraction mean over integers up to `10**15`, with "no float" stated explicitly. Validated before use
by confirming that a float-based implementation fails it by 3 tests (`10**30` squares, the variance
at `10**15`, and the non-integer rejection) while a correct integer reference passes 21/21.

| | GPU0 — IQ4_XS + Q8 engram | GPU1 — IQ3_S |
|---|---|---|
| hidden tests | **21/21** | **21/21** |
| turns | 9 | 8 |
| prompt tokens | 145,359 | 220,340 |
| generation tokens | **3,271** | **15,603** |
| largest single turn | 1,173 | **11,424** |
| wall clock | 37 s | 118 s |

**It did not discriminate.** Both models avoided float and computed exactly. That is the useful
result rather than a disappointment: it locates the earlier `a1_exact` failures precisely. The models
*can* do exact big-integer arithmetic when the requirement is explicit; `a1_exact` failed because
nothing in that task signalled that float precision mattered. The defect is in how the requirement
was communicated, not in the models' arithmetic.

It also produced the fourth cost crossover, in the opposite direction to GPU1's usual advantage — one
11,424-token turn made GPU1 4.8× more expensive here.

## Four-task totals — the answer to the A/B question

| task | skill | GPU0 | GPU1 | gen tokens GPU0 / GPU1 |
|---|---|---|---|---|
| ENG01 | spec → TWAL + aggressor | 21/21 | 21/21 | 19,684 / 8,757 |
| ENG02 | wire format: framing, CRC32, batching | 17/17 | 17/17 | 8,715 / 11,765 |
| ENG03 | debug touching-range merge, don't weaken tests | 13/13 | 13/13 | 3,353 / 2,329 |
| ENG04 | exact integer aggregation, no float | 21/21 | 21/21 | 3,271 / 15,603 |
| **total** | | **72/72** | **72/72** | **35,023 / 38,454** |

**Both configurations: 72 of 72 acceptance assertions across four tasks, all first-pass, zero
corrective attempts, zero external assistance.**

Cost ordering by task: GPU1 cheaper, GPU0 cheaper, GPU1 cheaper, GPU0 cheaper. Two each. Totals are
within 10 % of one another (35.0k vs 38.5k generation tokens) and dominated by single outlier turns
in both directions (19,684 on GPU0/ENG01; 15,603 on GPU1/ENG04).

**Conclusion, and it is the same one the variance work pointed to:** there is no measurable
difference in engineering capability between these two configurations on bounded, spec-driven work,
and no stable difference in token cost. The only difference that repeated across measurement windows
is throughput — GPU1 decodes ~24 % faster under concurrent load (203.8 vs 163.8 t/s median over
~4,000 endurance requests).

That is a productivity difference worth having, and it is the one to act on operationally. It is not
an accuracy difference, and it does not justify promoting either model.

## Reliability: ten graded runs per model, all passed

The four-task result above was one draw per task. Repeated to ten graded runs per model
(`runners/grade_rounds.py`, every run graded by the hidden suite, not self-reported):

| worker | graded runs | fully passed | assertions | wall clock |
|---|---|---|---|---|
| GPU0 IQ4_XS + Q8 engram | 10 | **10 (100 %)** | 198 | 37–137 s, median ~110 s |
| GPU1 IQ3_S | 10 | **10 (100 %)** | 198 | 22–262 s, median ~110 s |

Composition per worker: ENG01 ×5, ENG04 ×3, ENG02 ×1, ENG03 ×1.

**396 acceptance assertions, zero failures, zero corrective attempts, zero escalation.**

Two things this establishes that the single-draw table could not:

1. **Reliability on bounded engineering work is high for both.** 10/10 fully-passing runs gives a 95 %
   lower confidence bound around 72 % on the per-run pass probability — not proof of perfection, but
   far from the "one lucky draw" concern.
2. **Wall-clock is not a discriminator.** The spread runs 22 s to **262 s** across runs of the same
   task on the same model — a 12× range, larger than any difference between the two models. Any
   "accepted tasks per hour" figure from a handful of runs would be measuring scheduler noise.

This is the strongest statement the data supports, and it is a good result for both lanes.

### What remains unmeasured

- Reliability at `temp 0` (deterministic mode) was not run; the fleet operates at `temp 1.0`.
- The IQ3_XXS reliability comparison was not completed in this window (the frozen-suite comparison
  stands: one draw each, no separation).
- Cost per accepted task across the ten runs was not aggregated; the per-task crossovers make it
  likely to be a wash, but that is an expectation, not a measurement.

## Correction: the cost picture after repetition (supersedes the four-task version)

The earlier claim "no stable cost difference" was based on one run per task. With matched repetitions
(`runners/closed_loop.py`, records in `results/closed_loop_records.jsonl`):

| task | IQ4_XS n | median gen tokens | IQ3_S n | median gen tokens | ratio |
|---|---|---|---|---|---|
| ENG01 | 5 | 11,539 | 5 | 16,755 | **1.45×** |
| ENG04 | 3 | 7,896 | 3 | 8,396 | 1.06× |

**IQ3_S spends materially more tokens on ENG01** (the multi-file spec task) and the same on ENG04.
But the distributions overlap heavily — IQ3_S ranged 8,757–35,365 while IQ4_XS ranged 9,562–19,684, so
IQ3_S's *best* run is cheaper than IQ4_XS's *median*. With n=5 this is a direction, not an established
effect, and the 4× internal spread is larger than the between-model difference.

What matters operationally is that **median wall-clock is the same anyway**: 111 s vs 121 s on ENG01
and 79 s vs 90 s on ENG04. IQ3_S emits more tokens but decodes faster (203.8 vs 163.8 t/s measured over
~4,000 endurance requests), and the two effects cancel.

So the corrected statement is:

> The configurations differ in token efficiency but not in wall-clock cost per accepted task. IQ3_S
> uses more tokens on multi-file work; it decodes proportionally faster. Neither difference is large
> enough, at the repetitions available, to justify ranking them on cost.

A cost claim from a single run remains unsupportable — the four-task pass produced two crossovers and
the repeated pass produced one clear direction plus one wash.
