# q17 — Forensic audit of an ES backtest

[OWNER] Implement `audit(data)` in Python. Your entire answer must be one ```python fenced block containing a module defining that function. Return plain dictionaries, lists, strings, integers and null (`None`). Use exact integer arithmetic. The grader gives the function the decoded fixture and requires a pure calculation. Use Python built-ins or public computation helpers from `bisect`, `collections`, `dataclasses`, `enum`, `functools`, `heapq`, `itertools`, `operator` and `typing`. Do not access files, the network, processes, environment, or interpreter internals.

[OWNER] Reconstruct the evidence available when a strategy was frozen, then audit all strategies on the held-out sessions. Quantify how much higher the apparent held-out result would be if an analyst had selected the strategy on those same held-out results. Report the result for this supplied panel only. The exercise estimates neither statistical significance nor expected future performance. Sessions do not overlap.

[EXCHANGE] For ES, one index point is 5000 cents per contract, one outright tick is 1250 cents and one calendar-spread tick is 250 cents. This exercise uses outright prices only, as integer tick offsets from 5000 index points. Source: CME Group E-mini S&P 500 contract specifications, https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs.

## Inputs and observation times

[OWNER] Input is a dictionary with integer `freeze_time_ns`, `decision_time_ns`, `sealed_seq`, `commission_cents_per_contract_side`, `fee_cents_per_contract_side`, `exit_slip_ticks`, a nonempty list of distinct integer `strategies`, a list of `sessions` and a list of `events`. The commission, fee and slippage are nonnegative. Absolute timestamps are UTC nanoseconds. Each session is `{id, phase, open_ns, close_ns}`, where `id` is an integer and `phase` is exactly `train` or `test`. There is at least one session of each phase. Every training close is at or before the freeze and every test open is at or after the freeze. All test closes are at or before the audit decision. Use the supplied half-open intervals, including across daylight-saving changes.

[OWNER] A journal event is `{seq, strategy, session, event_time_ns, recv_time_ns, orders}`. The IDs identify members of the supplied panel. A row is a full report, so `orders: []` explicitly reports a trial with no orders. A higher sequence for the same pair is a full replacement. Each trial publication has event time at or after its session close. Sequence starts at 1. `sealed_seq` is the inclusive audit watermark already known at the decision. Rows above the watermark are outside this audit. A row is observable at a cutoff only if both its timestamps are at or before that cutoff. Duplicates of a sequence have identical fields except possibly receipt time. The array may be in any order.

[OWNER] First verify that each sequence in 1 through `sealed_seq` has an observable copy at the audit decision. An unobserved sequence cannot be inferred from a later report. A copy received exactly at the decision counts and can repair a gap. Use only observable copies when applying either cutoff. For each training pair, use the greatest sequence observable at the freeze. For each test pair, use the greatest sequence observable at the audit decision. A present row with an empty order list counts as evidence. An absent row makes that phase incomplete.

## Simulated executions

[OWNER] Each order is `{side, qty, limit_ticks, decision_time_ns, expires_ns, feature, prints, exit_quote}`. Side is +1 for buy and -1 for sell. Size is positive integer contracts. The order decision and expiry are inside its trial session, with expiry at or after its decision. Orders in a trial are independent and use disjoint liquidity. Each `feature` has `event_time_ns` and `recv_time_ns`. If either feature timestamp is later than the order's own decision, count one leaked order and exclude it entirely, before considering fills or missing evidence.

[OWNER] Each print is `{id, event_time_ns, recv_time_ns, price_ticks, qty, aggressor}`. The integer ID is scoped to the order. Copies agree except for receipt time. Aggressor is +1 for a buy, -1 for a sell, or 0 when unknown. For an eligible order, count each print ID once if there is a copy whose source is strictly after the order decision and at or before expiry, and whose receipt is at or before expiry. The print must have opposing aggressor and trade strictly through the order limit. For a buy use `price_ticks < limit_ticks`, and for a sell use `price_ticks > limit_ticks`. Sum qualifying print quantities and cap by order quantity. Credit every filled contract at the limit. A touch alone or a print with unknown aggressor supplies zero quantity under this synthetic execution rule. An eligible order with zero filled contracts counts as one unfilled order. A partial fill counts toward filled contracts and the unused balance expires.

[OWNER] `exit_quote` is null or `{event_time_ns, recv_time_ns, bid_ticks, ask_ticks}`. For a nonzero fill, the exit source must be at or after expiry and strictly before session close, and the quote receipt must be at or before the phase cutoff (freeze for training, audit decision for test). Otherwise the trial is incomplete. Receipt is at or after source for every feature, print, quote and journal event. Flatten filled contracts at the bid minus `exit_slip_ticks` for a long, or at the ask plus `exit_slip_ticks` for a short. Gross cents are filled quantity times signed exit-minus-entry ticks times 1250. Slippage is already part of this price calculation. Subtract two times filled quantity times (commission plus fee per contract per side) for net cents. A zero fill needs no exit quote.

## Selection and exact returned values

[OWNER] Require the complete training panel, including executable exits where required. Sum training net across training sessions by strategy and freeze the highest score, breaking ties by smaller integer strategy ID. Once frozen, the training choice and score stay fixed across the held-out audit. Require the complete test panel. Sum test net across test sessions by strategy and identify the same-panel test winner, using the same tie-break. The selection uplift is the test winner's net minus the frozen strategy's test net. All strategy scores are integer sums, with negative scores eligible.

[OWNER] Return exactly these keys. The three rightmost columns describe the values available at each level of completion.

| Key | `sequence_gap` or `training_incomplete` | `test_incomplete` | `complete` |
|---|---|---|---|
| `status` | the applicable string | `test_incomplete` | `complete` |
| `selected_strategy`, `training_net_cents` | null | frozen strategy ID and training score | frozen strategy ID and training score |
| `test_winner`, `test_winner_net_cents` | null | null | test winner ID and test net |
| `selection_uplift_cents` | null | null | test winner net minus frozen strategy test net |
| `test_realized_gross_cents`, `test_realized_net_cents` | null | null | gross and net sums for the frozen strategy's held-out orders |
| `test_unrealized_gross_cents`, `test_unrealized_net_cents`, `test_remaining_risk_cents` | null | null | each 0 after all filled orders are flattened and residual orders expire |
| `test_filled_qty`, `test_leaked_orders`, `test_unfilled_orders` | null | null | integer totals for the frozen strategy's held-out orders |

[OWNER] The sole string-valued result field is `status`. Its complete vocabulary and precedence, first applicable wins, is `sequence_gap` (the audit watermark is uncovered), `training_incomplete` (a required training row or exit is unobservable at its cutoff), `test_incomplete` (training succeeded but a required test row or exit is unobservable at its cutoff), and `complete` (both panels are complete, including when a retransmission repairs the sequence or orders are excluded as leaked). A reported zero differs from an unknown null.

[OWNER] This stage classifies q17 as non-risk-critical. The candidate budget is 8192 tokens, the grader timeout is 300 seconds, and the grader checks each mandatory case.
