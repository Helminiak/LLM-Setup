# q33 — One exposure across two ES maturities

## Candidate contract

[OWNER] Write a pure function `assess_portfolio(case)` that decides whether to accept one proposed order.
Two accounts in the same portfolio hold different ES outright maturities, A and B. A venue-local
or account-local check can accept an order that exceeds the portfolio's shared ES exposure cap.
The owner's policy counts both maturities one-for-one in one exposure bucket and gives no offset
credit. Compute the capital decision against the reconciled position and all working orders.

[OWNER] Return exactly one fenced ```python block containing a standalone Python 3 module with this
API and no surrounding text. Use exact arithmetic. The grader supplies ordinary JSON-shaped
Python objects and expects an ordinary dict with the exact fields and types below. The grader
calls the API twice with equal fresh inputs in the same process and evaluates the second return.
Permitted imports are bisect, collections, copy, dataclasses, decimal, enum, fractions, functools,
heapq, itertools, json, math, operator, re, statistics and typing. Treat inputs as the only source
of data. Filesystem, environment, network and subprocess access are forbidden.

### Inputs and ordering

[OWNER] All quantities, times, ticks, limits, order IDs and sequence numbers are integers. Prices
are outright ticks relative to the same arbitrary reference for each maturity. Each case has:

- `decision_time_ns`, `leg_limit` (same cap for A and B), `portfolio_limit`, `marks` (two tick
  prices in A/B order), and `proposal` with `leg` (0 for A, 1 for B) and nonzero signed `qty`.
- `checkpoint` with `seq` (last covered execution sequence), `lots` (two FIFO lists of
  `[signed_qty, entry_ticks]` pairs in A/B order), `orders` (list of
  `{"id": int, "leg": int, "qty": int}` with signed open leaves), `realized_gross_cents`
  and `cost_cents` (both portfolio totals before the events). Each leg is flat or contains
  lots of one sign. A positive signed quantity buys, and a negative quantity sells.
- `events` in ascending `recv_time_ns`, with list order breaking ties. Every event has
  `event_time_ns` and `recv_time_ns`. Apply events whose receive time is at or before
  `decision_time_ns`. Event time is descriptive, including for arbitrarily delayed reports.

[OWNER] Event `kind` is exactly one of the following.

| Kind | Additional fields and effect |
| --- | --- |
| `fill` | `seq`, `id` (working order ID), `qty` (signed filled quantity), `price_ticks`. Execute FIFO for the order's leg and subtract signed filled quantity from its leaves. Remove zero leaves. |
| `cancel_request` | `id`. An intent only. Keep the order and its leaves live until an acknowledgement or fill removes them. |
| `cancel_ack` | `seq`, `id`. Remove any remaining leaves for that order. A missing ID is a no-op for this event. |
| `reconcile` | `checkpoint`, same schema as the starting checkpoint. If its `seq` is at least the last covered execution sequence, replace both lots, all orders and both P&L totals atomically, and adopt its sequence. Equality permits an authoritative correction. Ignore older snapshots. |
| `halt` | No additional fields. Inhibit all new orders. |
| `release` | No additional fields. Authoritatively remove the inhibit. |

[OWNER] Start uninhibited. Halt and release use receive/list order and are independent of the
execution sequence and snapshots. For fills and cancel acknowledgements, skip `seq <= last
covered sequence` and otherwise apply the report and advance the sequence. Fixtures guarantee
valid reports after that filter and no unseen gaps other than those covered by a snapshot.
Fills can arrive after a cancel request. A snapshot already includes accounting through its
sequence. Apply no incremental P&L or cost to a duplicate, cancellation or snapshot.

### Arithmetic and decision

[EXCHANGE] One ES point is 5000 cents. An outright tick is 1250 cents. An ES calendar-spread tick
is 250 cents. Both instruments in this task are outrights.

[OWNER] For each executed contract, match the oldest opposite-sign lot first, removing one
contract from it. Realized gross per matched contract is 1250 times the entry-side sign times
(exit ticks minus entry ticks). Append any opening remainder at the fill price. Charge 625 cents
once per executed contract on each side. This represents the fixture allocation of a 1250-cent
round trip. The fill price already includes execution slippage. The proposal has no accounting
effect. Unrealized gross is the sum over open lots of signed quantity times (mark minus entry
ticks) times 1250. Gross is realized plus unrealized. Net is gross minus accumulated cost.

[OWNER] Let `position` be the signed lot sum per leg. Add the proposal as an extra working order
for the projection only. Per leg, sum positive leaves into buys and absolute negative leaves
into sells. The projected worst absolute size is
`max(abs(position + buys), abs(position - sells))`. This covers independent subsets of possible
fills. Sum both projected worst sizes for portfolio exposure. Both specified caps are inclusive.
For a rejected order, return the same proposed projection as diagnostic evidence.

[OWNER] Return these keys:

| Key | Value |
| --- | --- |
| `decision` | Exactly `"halted"` if inhibited, else `"leg_limit"` if either leg exceeds its cap, else `"portfolio_limit"` if the sum exceeds its cap, else `"approve"`. This is precedence order. |
| `approved_qty` | Signed proposed quantity on `"approve"`, otherwise 0. |
| `positions` | Two signed current positions in A/B order. |
| `working_qty` | Two `[buy_leaves, sell_leaves]` pairs in A/B order, from existing orders only. Both leaves counts are nonnegative. |
| `average_entry_ticks` | Two values in A/B order. Each is null for a flat leg, otherwise `[sum(abs(qty) * entry_ticks), abs(position)]` with no reduction of the pair. |
| `projected_leg_contracts` | Two projected worst sizes in A/B order. |
| `projected_portfolio_contracts` | Their sum, in contracts. |
| `realized_gross_cents`, `unrealized_gross_cents`, `gross_pnl_cents`, `cost_cents`, `net_pnl_cents` | Portfolio integer cents as defined above. |

[OWNER] No other output strings exist. Use `None` for JSON null. Do not mutate the input.
This API returns a decision and audit values only.

## Provenance

- [OWNER] E03 is the register's capital-constraints baseline. `evidence/label_outcomes.py`,
  `COST` and `outcome`, supply the research net-cost convention of one outright tick per
  round trip. This task adds a synthetic per-side allocation and a FIFO portfolio ledger.
- [OWNER] E02 supplies the point-in-time design precedent in `evidence/flow_engine.py`,
  `Engine.emit` and `Engine.feed`. This task's receive-time cutoff and accounting are its
  own rules. E10 is register context for the reconciliation problem. This packet contains
  no E10 bridge vectors, so all lifecycle semantics scored here are defined above.
- [VENDOR] E01's comparison matrix was consulted for scope. This assignment has no commercial
  decision oracle.

## Boundaries

- [EXCHANGE] ES monetary units come from the CME Group ES contract specifications recorded in
  `BASELINE.md`. [CME Group ES contract specifications](https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs)
- [VENDOR] Broker wire fields, acknowledgements and licensed indicator output are outside the interface.
- [OWNER] The equal exposure weights, caps, fill model, FIFO, costs and emergency authority above are
  synthetic assignment policy.
- [EMPIRICAL] Fixture outcomes are deterministic arithmetic examples. The assignment uses no measured
  correlations or execution-cost estimates.
- [HYPOTHESIS] Economic equivalence is the supplied scenario premise. Predicting actual cross-maturity
  basis or hedge effectiveness is outside the scored contract.

## Acceptance

[OWNER] Risk-critical. `deterministic_limits` covers projected cap arithmetic and priority,
`position_reconciliation` covers authoritative replacement and covered-message replay, and
`emergency_inhibition` covers persistent halt and authoritative release. Budget is 8192 model tokens and
300 seconds for the runner check.

[OWNER] The boundary triplets cover portfolio and leg sizes, snapshot sequences and halt receipt
time. Other fixtures exercise FIFO realized and unrealized P&L, exact cents beyond binary floating
point precision, partial fills, duplicate reports, a cancel/fill race and controlled recovery. Case
metadata identifies each regression probe's target and per-case verdict.

[OWNER] The shipped mutants are author-written regression probes. A3 independent mutant authorship
and A7 independent challenge remain pending.
