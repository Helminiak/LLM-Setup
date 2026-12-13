# OFEB-100 — Stage 1 closeout

Twenty quantitative engineering assignments, authored concurrently by two Codex subscriptions, each proven by an
independent solve, each mechanically validated, and accepted provisionally pending the later Claude review the
programme requires.

**Result: 20 of 20 provisionally accepted. 6 of 6 risk-critical accepted. 0 model runs. 260 cases. 60 defective
implementations.**

```
market microstructure (Q01-Q10)             10/10 accepted
statistical validity (Q11-Q12)               2/2 accepted
decision integrity (Q13-Q14)                 2/2 accepted
execution engineering + capital protection   2/2 accepted
validation (Q17-Q18)                         2/2 accepted
system integration (Q19-Q20)                 2/2 accepted
risk-critical (q13 q14 q15 q16 q19 q20)      6/6 accepted
```

## Authorship

MacBook Air Codex authored the odd assignments (q01, q03, q05, q07, q09, q11, q13, q15, q17, q19); 5090FE Codex
authored the even ones (q02, q04, q06, q08, q10, q12, q14, q16, q18, q20). Neither edited the other's directory.

## What the assignments require

Each is a single fenced Python module answering one question against integer fixtures, with prices in integer
ticks, quantities in integer contracts and money in integer cents. None can be passed by explanation.

| | |
|---|---|
| q01 | individual-order book reconstruction with snapshot watermarks, queue priority and receive-time causality |
| q02 | sequence-gap detection, snapshot recovery, duplicate-safe replay, DST session boundaries |
| q03 | absorption from aggressive execution, resting depth, replenishment and quote response, with abstention |
| q04 | absorption versus exhaustion under conflicting evidence |
| q05 | iceberg inference including alternative explanations and bounded attributable volume |
| q06 | liquidity sweeps versus cancellations and ordinary execution |
| q07 | price and normalised delta divergence across auction regimes |
| q08 | aggressor classification with unknown direction and an integer bias range |
| q09 | quantity-weighted volume profile, VPOC, HVN/LVN, contiguous value area |
| q10 | auction state: balance, imbalance, failed auctions, initiative versus responsive |
| q11 | causal 20-session minute-of-day baseline in exact rationals (mean and sample variance as numerator/denominator pairs) |
| q12 | conditional MFE/MAE distributions, rotations, censoring and sample uncertainty |
| q13 | multi-factor entry qualification with valid no-entry and exact risk sizing |
| q14 | dynamic trade-thesis invalidation from evolving order flow |
| q15 | adaptive stop and target under deterministic risk constraints, including remaining risk after costs |
| q16 | campaigning, FIFO partial exits, aggregate exposure and residual stop risk |
| q17 | backtest forensics: temporal leakage, selection uplift on held-out results, execution accounting |
| q18 | event-driven execution simulation: queue position, latency, partial fills, cancel/fill arbitration, net expectancy |
| q19 | order lifecycle, duplicate prevention, reconnect recovery, authoritative position reconciliation |
| q20 | closed-loop signal, execution and risk-control integration with nine safety invariants |

## Verification protocol

The author's reference and grader were never shown to the verifier. The non-authoring instance received only
`spec.md`, `task.json` and `fixtures/`, derived `independent.py` from the specification, and only then was its
solution graded by the author's grader. Every assignment passed that way.

Three checks were run by the supervisor, not by either author:

1. **Mechanical validation** — schema, reference accepted, every mutant caught, deterministic, case coverage,
   string vocabulary complete, every risk-critical invariant named by a case that exercises it.
2. **Stub resistance** — 20 tasks × 3 degenerate submissions (empty module, stub API returning `{}` for every
   plausible entry point, fluent prose with no fenced block): **zero acceptances**.
3. **Abstention resistance** — every task carries at least one positive case whose expected verdict is a
   substantive classification, so abstaining on everything fails everywhere.

## The defect log

**Twelve defects were found, and every one was in a specification or reporting contract — none in an engine's
arithmetic.** This is the single most important finding of Stage 1.

| Task | Defect | How it was caught |
|---|---|---|
| q04 | grader required a reason string the prompt never enumerated | independent solution returned a synonym and failed |
| q06 | `status` semantics undefined for mixed sweep/cancel evidence | verifier returned `abstain` where `complete` was expected |
| q08 | success reason `complete_classification` never enumerated | verifier used `all_trades_classified` |
| q02 | fixture contradicted its own duplicate-identity rule | two seq-11 events differing only in `recv_time_ns`; the written rule demanded abstention, the case demanded completion |
| q10 | zero-fill instruction contradicted replay-metadata expectation | `last_seq` 2 expected, 0 produced |
| q12 | eligible-count denominator unstated; then status semantics; then distributional encoding | three successive independent solves, each exposing the next unstated field |
| q18 | no cancel/fill arbitration; then an unstated rule; then two contradictory rules; then an undefined `fill_count` | five rounds, each a different specific defect |
| q14, q16 | risk cases carried no invariant tags | validator strengthened; both returned to AUTHORED until tagged |

Two further findings during verification were **not** task defects and are recorded so they are not mistaken for
them: the q17 and q19 failures were the verifier's own bugs (a two-item aggregate indexed as five metrics; a
transition-kind test against `delta` when kinds are `ack`/`fill`/`submit`), and an apparent scan result showing
all twenty graders demanding an undocumented CLI was my own false alarm — that stdin code is the graders' internal
child harness.

## Declared limitations

- **Acceptance is provisional.** The programme requires a later Claude review by a different model family. It has
  not happened; Stage 1 is not final until it does.
- **No model has been run.** These are assignment-bank readiness figures, not a measured qualification score. Any
  number here describes the benchmark, not any model.
- **Vendor behaviour is bounded.** q02 and q19 use owner-defined synthetic contracts. Real MDP 3.0 tag layouts and
  Rithmic wire mapping, fill identity across reconnects and cancel/replace races are declared outside the scored
  interface because we have not verified them.
- **Residual under-determination is recorded, not eliminated.** Verifiers documented open branches in most tasks
  (malformed-input policy, session counting, snapshot precedence, repeated cancels). They change no graded verdict
  today; if a model run shows a candidate losing points on one, it becomes a defect at that point.
- **Prose was never graded.** Where a task needs an abstention, the abstention is a graded value, not a judgement
  about the quality of an explanation.
- **Thinnest coverage**: q12 and q14 each carry a single positive case. Both have several assertions per case, but
  they are the assignments most likely to admit a partially correct implementation.

## State left behind

Both production lanes untouched and healthy throughout; the stability observation ran without interruption from
this work. No model loaded, no benchmark executed, no promotion, no merge, no deployment. Claude not engaged.
