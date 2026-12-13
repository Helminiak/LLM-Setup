# OFEB-100 — assignment map Q41–Q100

Extends the Stage 2 map. Ten domains per stage, two genuinely distinct assignments each, so the bank reaches 100 with
every domain represented twice rather than one topic repeated. Each entry names the question the candidate must answer,
not the feature it must implement.

## Stage 3 (Q41–Q60)

| Domain | Assignments |
|---|---|
| liquidity formation and withdrawal | Q41 hidden liquidity formation from replenishment asymmetry; Q42 withdrawal detection ahead of a move, with the false-positive case stated |
| order-flow toxicity | Q43 adverse selection after a passive fill; Q44 flow that predicts continuation versus flow that predicts reversal, with the discriminating statistic named |
| volatility and regime | Q45 realised-versus-implied divergence from our own tape; Q46 regime change detection with a stated hysteresis rule and a false-alarm budget |
| spread and queue economics | Q47 queue-position economics for a market maker; Q48 spread widening as a signal versus as a cost |
| auction mechanics | Q49 opening and closing auction imbalance projection; Q50 halt and reopen behaviour with unknown-state handling |
| position and capital management | Q51 portfolio-level exposure against correlated instruments; Q52 drawdown control that must not be overridden by signal strength |
| execution algorithms | Q53 participation-rate scheduling under a volume forecast; Q54 implementation shortfall attribution across arrival, impact and timing |
| data quality | Q55 out-of-order and duplicated exchange records with authoritative correction; Q56 session-boundary and clock-skew handling without silently dropping reports |
| hypothesis falsification | Q57 a claimed edge tested against the evidence that could have refuted it; Q58 multiple-comparison control across a family of variants |
| audit and reporting | Q59 reconstructing what a strategy knew at a decision time from the record alone; Q60 stated uncertainty in a published performance figure |

## Stage 4 (Q61–Q80)

| Domain | Assignments |
|---|---|
| market impact | Q61 impact estimation from our own executions; Q62 transient versus permanent impact separation |
| cross-instrument | Q63 lead-lag between ES and NQ without assuming direction; Q64 basis and calendar-spread arbitrage boundaries |
| risk controls | Q65 kill-switch semantics and release authority; Q66 exposure limits that must bind before an order is sent |
| attribution | Q67 signal versus execution attribution of realised PnL; Q68 cost attribution with no double counting |
| backtest integrity | Q69 survivorship and selection in an instrument universe; Q70 look-ahead introduced by a data revision |
| operational reliability | Q71 reconnect during an open position with authoritative reconciliation; Q72 duplicate-prevention across a process restart |
| statistical estimation | Q73 confidence intervals that respect serial dependence; Q74 estimator choice under small samples with a stated bias direction |
| order types and semantics | Q75 stop versus stop-limit behaviour under a gap; Q76 cancel-replace races and their accounting |
| strategy construction | Q77 combining conditionally independent signals; Q78 signal decay and re-estimation cadence |
| limits of evidence | Q79 when the data cannot distinguish two explanations; Q80 declaring a result not actionable |

## Stage 5 (Q81–Q100)

| Domain | Assignments |
|---|---|
| adversarial review | Q81 an implementation that passes its tests but is wrong; Q82 a grader that is too permissive, detected from outside |
| capital protection | Q83 an emergency control that must survive any event ordering; Q84 fail-safe behaviour when the authoritative state is unknown |
| regulatory and audit | Q85 reconstructing an order's full lifecycle for audit; Q86 timestamp discipline across systems |
| quantitative research | Q87 an effect that disappears under a correct control; Q88 a conditioning variable that is a proxy for time of day |
| execution realism | Q89 fill probability that depends on queue position, not on touch; Q90 slippage under a thin book |
| data provenance | Q91 distinguishing vendor correction from a new observation; Q92 provenance of a derived statistic |
| system integration | Q93 the correct behaviour when two components disagree about position; Q94 recovery that must not double-count |
| model evaluation | Q95 measuring a detector against a behavioural reference without claiming superiority; Q96 separating capability from prompt compliance |
| risk of overfitting | Q97 a parameter chosen on the same data used to judge it; Q98 a rule that only works in one regime |
| closing judgement | Q99 stating what a benchmark result does and does not establish; Q100 an end-to-end decision under incomplete evidence with an explicit abstention |

## Rules carried forward

Two positive cases minimum, an alternative correct implementation, invariant-specific mutants, a Provenance section
against the evidence register, and a Boundaries section with ``[EXCHANGE]` `[VENDOR]` `[OWNER]` `[EMPIRICAL]`
`[HYPOTHESIS]` tags. Commercial behaviour is a reference, never an oracle. Twenty of the hundred stay reserved as a
balanced holdout and are never used for authoring calibration.
