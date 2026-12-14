# OFEB-100 Q47 — What is queue priority worth?

## Provenance

- [OWNER] The Q47 entry in `ASSIGNMENT-MAP-Q41-Q100.md` asks for queue-position economics. The
  reuse baseline is the E02, E03 and E08 material referenced by Q01, Q15 and Q18 in
  `EVIDENCE-REGISTER.md`. This task extends that work with a paired valuation of keeping a quote
  versus paying one tick to improve it, plus a decision that can abstain when the available queue
  bounds do not settle the ranking.
- [OWNER] E02 supplies the integer price-level and snapshot concepts and the separation between
  causal book state and later outcome labels. See `evidence/flow_engine.py`, `on_mbo`,
  `on_second` and `feed`. E03 supplies the research convention of subtracting a single one-tick
  round-trip cost from each filled contract's gross outcome. See `COST` and `outcome` in
  `evidence/label_outcomes.py`. Q47 uses a supplied terminal mark instead of stop/target passage and
  models no separate slippage charge.
- [EMPIRICAL] E08's exporter capture found both order IDs on 73% of TRADE records when checking ID
  presence in one 5.9-hour session. The same evidence describes grouping prints by
  `execution_start/end`. See “Data we verified is available for custom builds” in
  `evidence/FLOW42-MATRIX.md` and `on_trade` in E02. Q01 and Q18 in the register record that the
  capture does not establish queue priority or latency.
- [VENDOR] E01's VolLiqMeter row and E05's pipeline and component-role sections are behavioural
  references for liquidity display and tape/auction context. The matrix is a comparison record and
  the theory-of-operation report is a static code inspection. Neither supplies a queue-priority
  trace or a quote-selection oracle. No commercial output is graded.

## Boundaries

- [EXCHANGE] The 1250-cent tick conversion is the ES outright tick value recorded in
  `BASELINE.md`, which cites the [CME ES contract specifications](https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs).
  No matching or message rule is scored as an exchange claim.
- [OWNER] All snapshots, clocks, queue bounds, cancellation order, fill mechanics, horizon
  marks, scenario weights and rankings below are synthetic. This research benchmark gives
  counterfactual markouts. It has no live order gateway, realized P&L ledger, position or capital
  protection control. The invariant names describe the scorer's valuation contract.
- [VENDOR] Bookmap, Flow42, TTW, Rithmic and NinjaTrader timing, feed layouts and actual queue
  placement are outside the input contract. Live queue position would require priority-bearing
  evidence and a synchronized order-arrival trace. The packet establishes neither.
- [EMPIRICAL] There are no measured policy returns, fill odds or market forecasts in this task.
  Fixture weights are given scenario weights. The metric bounds are over admissible queue
  positions, with no confidence-level interpretation. E04's session-block inference, LOSO at
  every stop, BH and definition-freeze gate govern empirical research. This task runs no
  empirical inference and consumes no marker data.
- [HYPOTHESIS] Whether a tighter quote improves net returns on real ES orders is untested.
  Only the choices implied by the stated inputs are graded.
- [OWNER] The four graded invariants are `causal_snapshot`, `queue_consumption`,
  `paired_net_economics` and `robust_policy`. The runner budget is 8192 candidate tokens and
  300 seconds for the check. The grader limits the candidate subprocess to 12 seconds.
  The packet check uses its absolute root by default. In another checkout, set
  `OFEB100_ROOT` to the absolute directory containing `tasks/` (typically `tools/campaign/ofeb100`).

## Candidate contract

[OWNER] Implement `queue_economics(data)` to value three counterfactual actions for one passive
ES outright quote. `keep` retains the current quote and priority. `improve` moves the quote one
tick toward the opposite side. `withdraw` leaves no quote. Return the valuation and the choice
supported by the observed queue bounds. This is a deterministic synthetic model.

[OWNER] Submit exactly one ```python fenced block containing the module and no other text.
Your function receives a dictionary of JSON-compatible values. Return a dictionary of plain JSON
values with only the specified keys. Use integer arithmetic throughout, without floats, I/O,
network, environment access or subprocesses. The grader calls the function repeatedly in one
process with fresh inputs. Calls must be independent. Python built-ins and these standard-library
modules are available if needed: `collections`, `copy`, `dataclasses`, `functools`, `itertools`,
`math`, `operator`, `statistics`, `typing`, `__future__`.

### Inputs and causal selection

[OWNER] Input fields are exactly `side`, `qty`, `decision_time_ns`, `snapshots` and
`scenarios`. All numeric fields contain integers. `side` is `"bid"` or `"ask"` and
`qty` is from 1 through 64 contracts. Price levels are signed ticks relative to a common
arbitrary reference within this request. All times are on one synthetic nanosecond clock.

[OWNER] Each snapshot contains `event_time_ns`, `recv_time_ns`, `bid_ticks`, `ask_ticks`
and `ahead`. Its ask exceeds its bid. Both times are nonnegative and receive time is at least
event time. A snapshot is eligible only if both times are at most `decision_time_ns`.
Use the eligible snapshot with greatest `(event_time_ns, recv_time_ns)` in lexicographic order.
Input order is arbitrary. Rows sharing both times are exact duplicates. Snapshots are full
replacements, so a newer eligible `ahead: null` supersedes an older known estimate.
A known `ahead` is a closed interval `[lo, hi]` with `0 <= lo <= hi <= 64`. It gives
every possible integer count of contracts in front of the keep quote on the chosen side.

[OWNER] The scenario list is nonempty and has at most 64 rows. Each row contains positive
`weight`, nonnegative `cancel_ahead`, `keep_take`, `improve_take`, and signed
`mark_ticks`. These are scenario assumptions supplied at the decision, with no snapshot or
execution-report status. A row pairs the two actions' respective potential trade quantities at
their quote prices with a common terminal mark. The two actions are evaluated separately.
Repetitions are valid weighted scenarios. Inputs follow this schema and require no validation.

### Valuation

[OWNER] The keep price is the selected bid for `"bid"` or selected ask for `"ask"`.
Improvement is available only when the spread is at least two ticks. Its price is the keep
price plus one tick for `"bid"` or minus one tick for `"ask"`. In this synthetic model the
improved quote starts with zero ahead. Set the improved valuation to null when unavailable.

[OWNER] For a possible keep depth `a`, apply the scenario's cancellations to the queue ahead
before its trades. Remaining ahead is `max(0, a - cancel_ahead)`. Cancellations cannot fill
the quote, even when they exceed `a`. The keep fill is
`min(qty, max(0, keep_take - remaining_ahead))`. The improve fill is
`min(qty, improve_take)`. The same `a` applies across every scenario when valuing one
possible starting queue depth. It is unknown at decision time. Unfilled contracts earn and
cost zero.

[OWNER] For a fill of `f` contracts at quote price `p` and terminal mark `m`, the signed
tick move is `m - p` for `"bid"` or `p - m` for `"ask"`. Gross markout in cents is
`f * signed_move * 1250`. Cost is `f * 1250` cents, charged once per filled contract under
the supplied round-trip convention. Net is gross minus cost. Withdraw has zero net in all
scenarios. These amounts value hypothetical fills through the terminal mark.

[OWNER] For each available quote and a fixed starting depth, multiply each scenario's fill,
gross, cost and net by that scenario's weight, then sum by field. Preserve the joint
fill/mark pairing and use total scenario weight as the common denominator. Return the integer
numerators, without dividing or rounding. Take each field's minimum and maximum over all
admissible starting depths. The extrema are marginal per field and can occur at different
depths. Interior depths can be extrema. Net bounds come from the weighted net at each depth.

### Output and precedence

[OWNER] Return exactly the following keys.

| Key | Value |
|---|---|
| `action` | One of `"keep"`, `"improve"`, `"withdraw"`, `"abstain"` |
| `reason` | One of `"robust_choice"`, `"queue_sensitive"`, `"missing_snapshot"`, `"unknown_queue"` |
| `total_weight` | Sum of scenario weights on every path |
| `keep` | Valuation dictionary, or null if there is no eligible snapshot or its ahead is null |
| `improve` | Valuation dictionary, or null if there is no eligible snapshot or the spread is below two ticks |

[OWNER] Each valuation dictionary has exactly `fill_contracts`, `gross_cents`,
`cost_cents` and `net_cents`. Every value is an inclusive integer pair `[min, max]`
of weighted numerators. Improve has identical endpoints. There is no valuation for withdraw.

[OWNER] Apply the following precedence.

1. With no eligible snapshot, return `"abstain"` and `"missing_snapshot"`. Both valuations
   are null.
2. If that snapshot has null `ahead`, return `"abstain"` and `"unknown_queue"`.
   Report improve's valuation if the spread permits it.
3. At each admissible keep depth, choose the available action with greatest weighted net.
   On ties prefer withdraw, then keep, then improve. A single winning action across all
   depths yields that action and `"robust_choice"`.
4. If the winning action varies across depths, return `"abstain"` and `"queue_sensitive"`.
   Report both valuations subject to price availability.

### Example

[OWNER] At decision time 100, an eligible snapshot with bid 400, ask 403 and ahead `[1, 1]`
is used for a bid of two contracts. With one scenario of weight 2, `cancel_ahead = 0`,
`keep_take = 2`, `improve_take = 2` and `mark_ticks = 403`, keep fills one at 400
and improve fills two at 401. Both weighted nets are 5000 cents. The action is `"keep"`
with reason `"robust_choice"` and total weight 2. Keep has fill, gross, cost and net
pairs `[2, 2]`, `[7500, 7500]`, `[2500, 2500]` and `[5000, 5000]`.
Improve has `[4, 4]`, `[10000, 10000]`, `[5000, 5000]` and `[5000, 5000]`.
