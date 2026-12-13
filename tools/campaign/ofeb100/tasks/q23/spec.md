# Q23 — Reconcile price structure with signed tape

[OWNER] Implement `assess(payload)` in Python 3. Return the entire answer in a single ```python fenced block with no surrounding text. The grader calls the API twice in one process with identical input values and grades only the second return value. Use Python's standard library. Filesystem, network, environment and subprocess access are prohibited.

## Input

[OWNER] The input is a dict with exactly the following keys. Prices are integer ES outright ticks relative to 5000.00 index points. Quantities are integer contracts. The fixture timestamps are integers in UTC nanoseconds on a synthetic clock. All rows refer to one ES outright instrument and one session. Session selection and opening-range construction are upstream.

| Key | Value |
|---|---|
| `decision_time_ns` | Decision cutoff. |
| `opening_range_ticks` | Closed interval `[low, high]` in ascending order, with distinct endpoints. The range is already frozen and available at the cutoff. |
| `structure` | An object with `event_time_ns`, `recv_time_ns` and `price_ticks`, or `None` when no price snapshot exists. |
| `tape` | Unordered list of trade objects. Each has `event_id` (integer), `event_time_ns`, `recv_time_ns`, `side` (`buy`, `sell` or `unknown`) and `contracts` (positive integer). Repeated IDs are identical copies. The empty list supplies zero known contracts and delta zero. |

[OWNER] Inputs conform to the schema. A source clock can report an event time later than receipt time. For a structure snapshot or tape row to count, event time must be in the closed interval `[decision_time_ns - 10_000_000_000, decision_time_ns]` and receipt time must be at or before the cutoff. Discard rows outside this interval or received after the cutoff. Count each admissible tape ID once.

## Evidence and precedence

[OWNER] Determine structure and tape independently. Each direction field is exactly one of `long`, `short`, `neutral` or `unknown`.

- Structure is `unknown` if its snapshot is missing or inadmissible. Otherwise, it is `long` at least 2 ticks above the frozen high, `short` at least 2 ticks below the frozen low, and `neutral` everywhere else.
- Compute `known_contracts` as buy plus sell contracts and `delta_contracts` as buy minus sell contracts over admissible unique IDs. An `unknown` side contributes to neither. Tape is `unknown` below 20 known contracts regardless of delta. With at least 20 known contracts, it is `long` for delta at least +5, `short` for delta at most -5, and `neutral` in between.

[OWNER] Return a dict with exactly `structure`, `tape`, `known_contracts`, `delta_contracts`, `decision` and `reason`. The contract names directional disagreement through `opposed` and the two direction fields. Apply the first matching row.

| Condition | `decision` | `reason` |
|---|---|---|
| Either direction is `unknown` | `abstain` | `missing_evidence` |
| Either direction is `neutral` | `abstain` | `neutral_evidence` |
| Directions are opposite | `abstain` | `opposed` |
| Both are `long` | `long` | `aligned` |
| Both are `short` | `short` | `aligned` |

## Provenance

- [OWNER] E02, [flow_engine.py](../../evidence/flow_engine.py), computes signed trade participation in `on_trade` and `on_second`. Its `_detect_breakouts` uses signed price displacement from an opening-range level, and `_combo_on_accept` tests whether signed delta supports the breakout. This assignment reuses signed displacement and delta. The fixtures start from a frozen range and supply their own causal tape window and sufficiency floor. The E02 implementation signs non-buy trades as sells. This contract excludes `unknown` sides from both volume and delta because their contribution cannot be signed.
- [VENDOR] E05, [THEORY_OF_OPERATION.md](../../evidence/THEORY_OF_OPERATION.md), pipeline steps 3 and 5, is a decompilation-derived analysis identifying separate session breakout and tape data and a classifier context with tape status. E01, [FLOW42-MATRIX.md](../../evidence/FLOW42-MATRIX.md), records a coverage gap for the 17-state Auction Engine and a difference between TTW's decaying Market Volume Imbalance and Flow42's footprint diagonal imbalance. That difference is about the statistic computed. The packet has no paired output trace to resolve event-level discrepancies.
- [OWNER] The independent sufficiency tests and explicit abstention with both sides exposed are the assignment's additions. All examples are synthetic. No marker corpus, including holdout markers, enters the task.

## Boundaries

- [EXCHANGE] One ES point is 5000 cents per contract. The outright tick is 1250 cents per contract and the calendar-spread tick is 250 cents per spread. This task uses outright ticks and reports no monetary or spread quantities. [CME ES specification](https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs), as pinned in [BASELINE.md](../../BASELINE.md).
- [VENDOR] The recorded component roles are behavioural references. Vendor classifiers, imbalance fields and tape thresholds are outside the scored API.
- [OWNER] The decision is an offline annotation. There are no orders, positions or capital controls, so the task is non-risk-critical. Budget is 8192 candidate tokens and 300 seconds for grading.
- [EMPIRICAL] E01 reports that 73% of TRADE records carry both aggressor and passive order IDs in its exporter archive analysis. The matrix reports 391,764 aggressor groups formed from execution-start and execution-end markers over the 5.9-hour session. This measures attribution coverage. The task contains no paired observations for estimating cross-detector agreement.
- [HYPOTHESIS] Whether agreement predicts returns remains untested. The contract grades only the annotation.
