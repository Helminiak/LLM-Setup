# Engineering value of the OFEB-100 assets, measured

OFEB-100 has two deliverables. Benchmark acceptance is one. The other is a library of executable
reference implementations for the quantitative engineering DR100 actually needs. This document measures
the second, because 73 of the 99 assignments are not accepted and acceptance status is the wrong lens on
them.

## 1. Reference correctness is not grader coverage

Measured by re-running `validate_assignment.py` across all 99 task trees at commit `9eeccf9`:

| measurement | result |
|---|---|
| tasks mechanically VALIDATED | **99 / 99** |
| reference passes its own suite (REFERENCE PASS, zero failed assertions) | 99 / 99 |
| independent second implementation passes the same suite (ALT PASS) | 99 / 99 |
| deterministic across two in-process calls (DETERMINISTIC) | 99 / 99 |
| mutants caught | **100 % in every task** (min = median = 100 %) |
| non-accepted tasks whose reference is mechanically correct | **72 / 73** |

The single exception is **q51**, and it is not an engineering defect: its entry point takes two
positional arguments where the `ofeb-grade/1` protocol passes a single payload, so it cannot be
expressed or graded under the protocol at all. That is a protocol incompatibility with a known fix
(rewrite the entry signature), not a wrong reference.

**The distinction that matters:** a *reference defect* means the reference implementation itself is
wrong, and the asset is unusable. A *grader coverage defect* means a wrong implementation could pass the
suite, and the asset is still correct but the score is not trustworthy. Every open finding in this
campaign is the second kind. No open finding has been shown to be the first kind.

This inverts the way the backlog has been treated. A card at run cap with nine open findings is not a
broken asset. It is a correct reference implementation whose suite under-specifies nine behaviours. The
code is shippable; the *scoring* is not.

## 2. What the open findings actually are

Classified from the recorded finding text against the task's own spec and prompt:

| shape | meaning | cards |
|---|---|---|
| unisolated fixture | a case names the rule, but two conditions co-vary so the rule cannot be falsified | 11 |
| missing case | no case reaches the behaviour at all | 10 |
| material sub-rule untested | a rule stated in the spec has no discriminating case | 30 |
| documentation / provenance only | the text, not the behaviour | **1 (q32)** |

The earlier claim of eight documentation-only cards was **wrong** and has been withdrawn. The strict
test — does the finding name a behaviour the spec requires — leaves exactly one. Q85 in particular was
checked by execution, not by reading:

- `m24_future_records_included` is caught on `causality_future_fill_ignored`,
  `causality_future_fill_does_not_close_gap` and `boundary_future_received_one_over_as_of`.
- `m25_cutoff_strict_lt` is caught on `boundary_received_at_equal_as_of_visible`.
- `m64_validate_future_records` is caught on `causality_future_conflicting_repeat_ignored` and
  `causality_future_malformed_record_ignored`.

So the causal oracle defect Codex alleged against Q85 **is resolved and demonstrated**: an
implementation that reads future data, or that validates a future malformed record before the cutoff,
fails on a named causality case. Q85 nevertheless has one material finding outstanding and therefore
**cannot be closed by citation** — exactly the caution the owner raised, and it survives verification.

## 3. Value to DR100, by capability family

Non-accepted tasks, grouped by what the reference implementation gives DR100. HOLD cards are included
in the counts but are not candidates for work.

| family | tasks (non-HOLD / HOLD) | what the reference implementation is worth to DR100 |
|---|---|---|
| causality and evidence integrity | 16 / 3 | Executable specifications of never reading the future: as-of reconstruction, timestamp discipline across systems, duplicate prevention across a process restart, recovery that must not double count, fail-safe behaviour when authoritative state is unknown, control for confounders and for a conditioning variable that is really a time-of-day proxy. This is the replay and backtest integrity layer. |
| order execution | 17 / 2 | Cancel-replace races and their accounting, halt and reopen with unknown state, session boundaries and clock skew, out-of-order and duplicated exchange records, spread and queue economics, slippage under a thin book. |
| position accounting | 5 / 0 | Basis and calendar-spread arbitrage boundaries at the 1250/250 cent ticks, cost attribution with no double counting, realised-versus-signal attribution. |
| risk management | 4 / 0 | Exposure limits that must bind before an order is sent, drawdown control that signal strength may not override, kill-switch and release authority, hysteresis that survives any event ordering. |
| statistics | 14 / 2 | Multiple-comparison control across a variant family, stated uncertainty in a published figure, signal decay and re-estimation cadence, estimator choice under small samples, declaring a result not actionable, provenance of a derived statistic, a rule that only works in one regime. |
| order-flow detection | 1 / 3 | Withdrawal ahead of a move with an explicit false-positive case, absorption, iceberg inference under uncertainty, replenishment asymmetry. |
| research judgement | 5 / 1 | Adversarial audit, detecting a grader too permissive from the outside, abstention under incomplete evidence. |

## 4. Exhausted assignments

29 non-HOLD cards are at run cap with 100 open findings. For each, the minimum corrective work is
**grader-side only**: encode the named behaviour as one split case plus one mutant that would otherwise
pass. No reference change is required on any of them, because 72 of 73 references are already correct.

That makes the work genuinely small — one fixture and one mutant per finding, bounded by the existing
`validate_assignment.py` gate and the existing discrimination requirement — but it is not free, and the
SOP cap is what blocks it, not difficulty.

Narrow authorization is requested only for the cards whose capability is load-bearing for DR100 rather
than for benchmark quality:

| task | capability | why it justifies a run |
|---|---|---|
| q84 | fail-safe when authoritative state is unknown | dangling state after a restart is a live-money failure mode |
| q94 | recovery must not double count | position drift after reconnect |
| q55 | out-of-order and duplicated exchange records | the everyday failure of any market data feed |
| q56 | session boundary and clock skew | silent report drops at the boundary |
| q93 | two components disagreeing about position | reconciliation truth |
| q52 | drawdown control not overridable by signal | risk override |
| q83 | emergency control surviving any ordering | kill-switch integrity |
| q65 | kill-switch semantics and release authority | release control |

Each would be authorised as **one** coverage-only run: fixtures and mutants, `reference.py` frozen, and
the run must show a mutant dying on an added case via `ofeb-discriminate.py`. No card gets two.

## 5. Work that needs no authorisation

27 non-HOLD cards are at three recorded runs or fewer and therefore still have SOP allowance. Eight have
been given their guided record and are running now, chosen for DR100 value rather than finding count:
q84, q94, q86, q72 (causality), q64 (position accounting at calendar-spread boundaries), q66 (exposure
limits), q76 (cancel-replace races), q62 (transient versus permanent impact).

## 6. What is preserved

- All 11 HOLD cards and their dispositions: q01, q02, q03, q05, q06, q14, q17, q20, q21, q22, q41.
- Every run history, receipt and finding, including the 40 worker outputs committed as unaccepted
  evidence in `9eeccf9`. Nothing was reverted and no counter was reset.
- The frozen accepted set of 26 tasks with directory digests (`FROZEN-SUBSET.json`, commit `5e175d4`).
- Independent acceptance is unchanged: a card closes only on an independent audit returning SOUND with a
  receipt bound to the current artifact hash. Nothing in this document accepts a card by argument.

## 7. Model qualification

The frozen subset is the only evaluation set. The comparative block already on record
(`QUALIFICATION.json`, first-attempt rule: one answer per task, no feedback, no retry) covers three
configurations on seven frozen tasks:

| model | route | score |
|---|---|---|
| deepseek-flash-1017 | Nous subscription | 7 / 7 |
| qwen4-35b-a3b | local, GPU lane | 3 / 7 |
| gsq-iq3s-262144 | local, BASE-GSQ-001 IQ3_S `:19098`, temperature 0 | 2 / 7 |

Both 5090 endpoints answer (`:19297` and `:18999` return 200), and the protocol, the grader and the
frozen set all exist. What does not exist is a driver that sends a task to a local endpoint and scores
the answer with the task's own grader — the original block was produced by a scratch script that is no
longer in the tree. Extending the comparison from 7 to 26 tasks needs that driver, and writing one is
infrastructure, so it is not done here. Two honest options: treat the existing seven-task block as the
comparative qualification, or authorise a thin reuse-only driver that calls the existing protocol and
grader and adds no new schema.
