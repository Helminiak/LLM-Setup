# Q15 — Adapt an ES stop and target inside a deterministic risk budget

[OWNER] Implement `manage(data)`, a pure Python function that decides whether to propose an amendment to a reconciled protective pair for an existing synthetic outright ES position. Tighten the stop with favorable motion and volatility, contract the target when called for, and check exact remaining risk after costs, slippage and an explicit gap buffer.

[EXCHANGE] One outright ES tick is 1250 cents per contract and four ticks are one point. Source: [CME E-mini S&P 500 contract specifications](https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs).

[OWNER] Prices are signed integer outright ticks relative to the fixture's zero reference. Quantities are integer contracts and money is integer cents. Use integer arithmetic. A pair in this contract is an acknowledged stop and target for the same position, with a common exit side. An amendment proposal names the intended pair as a unit and has no execution side effects. Venue atomicity, actual fills, acknowledgement behavior, and emergency order submission are outside this API. The input is an owner-defined synthetic protocol with no vendor specification dependency. The gap buffer specifies a stress scenario and is not a claim about the worst possible execution.

## Input and time

[OWNER] The input dict contains `decision_time_ns`, `sessions`, `events`, and `limits`. Times are integer UTC nanoseconds. Each session has integer `id`, `open_ns`, and `close_ns`. IDs are unique, and intervals are disjoint and include the open and exclude the close. The supplied UTC bounds already reflect any DST offset shift. Select the interval containing the decision time.

[OWNER] Each event has integer `session` (session ID), nonnegative integer `seq`, string `kind` (exactly `snapshot` or `delta`), integer `event_time_ns`, integer `recv_time_ns`, and dict `groups`. An event is eligible only for the selected session, with source time inside the session and both timestamps at or before the decision time. Source time can exceed receive time due to synthetic clock skew. Input and receipt order can differ from sequence order. Duplicates of the same kind and sequence agree except for receive time. Apply them once.

[OWNER] The eligible snapshot with greatest sequence provides all three groups through its `seq`. Discard deltas at or below that sequence. Distinct eligible deltas above it must run consecutively from snapshot sequence plus one through the highest eligible delta sequence. An empty suffix is valid. A gap blocks decisions until an eligible retransmission or covering snapshot resolves it. In increasing delta sequence order, replace each mentioned group in full and retain unmentioned groups.

[OWNER] Each group is null or a dict with the following fields and integer `observed_ns`, the UTC source time of that observation, no later than the containing event time. A delta can replace a group with null. A snapshot may carry older observations. A group is stale when decision time minus its observation time is strictly greater than `limits.max_age_ns`. Exactly the limit is usable.

- [OWNER] `market` contains integer `bid_ticks`, `ask_ticks` (ask at least bid), and `volatility_ticks` (at least one).
- [OWNER] `position` contains signed integer `qty` (positive long, negative short, zero flat), integer `entry_ticks` (null only if flat), integer `realized_gross_cents` for already closed contracts, and nonnegative integer `realized_costs_cents` for those closed contracts, including both sides' costs. The entry basis of the remaining contracts is a single integer tick provided by the fixture.
- [OWNER] `protection` contains integer `exit_side` (+1 buy, -1 sell, 0 no side), nonnegative integer leaves quantities `stop_qty` and `target_qty`, and `stop_ticks` and `target_ticks` (each an integer or null). For a flat position, reconcile only when exit side and both quantities are zero and both levels null. For any open position reconcile only when the exit side opposes the position, each leaves quantity equals absolute position quantity, and both levels are non-null. Leaves quantities are compared separately because the two orders are alternatives. A position update without a matching protective quantity update can expose an oversized leg after a partial fill.

[OWNER] The fields in `limits` are nonnegative integers `max_age_ns`, `risk_budget_cents`, `commission_cents_per_contract_side`, `fee_cents_per_contract_side`, `stop_slip_ticks`, and integer `gap_ticks` of at least one. Inputs obey these types and constraints. No malformed-input interface is required.

## Stop, target, and money

[OWNER] Let `q = abs(qty)`, `d` be +1 for long or -1 for short, and `c` be commission plus fee for one contract on one side. For an open position the mark is the bid for a long or ask for a short. Work in favorable-direction offsets from entry. Define `M = d * (mark_ticks - entry_ticks)`, `S = d * (stop_ticks - entry_ticks)`, and `T = d * (target_ticks - entry_ticks)`. A reconciled active exit has been touched or crossed when `M <= S` or `M >= T`. Block any amendment on a touch or cross. The quote alone gives no authoritative fill. Continue to use the acknowledged position for reporting.

[OWNER] For a stop at favorable-direction offset `s`, set `H = stop_slip_ticks + gap_ticks`. Remaining risk under the specified stress is `q * max(0, 1250 * (H - s) + 2 * c)` cents. This represents net loss on open contracts measured from entry basis in the stop stress scenario, including both sides' costs. Do not offset this loss with realized profits. A stop at entry retains cost, slippage and gap exposure.

[OWNER] When the active pair is reconciled and untouched, first set the candidate stop offset to `max(S, M - 2 * volatility_ticks)`. At `M >= 6` also floor that offset at zero. Tighten further if needed to meet the budget, without relaxing the stop. The smallest permissible offset for the budget is `H - (risk_budget_cents // q - 2 * c) // 1250`, where `//` is floor division even for a negative numerator. Take the maximum of this bound and the candidate stop offset. A stop offset above `M - 1` cannot be proposed. The candidate target offset is `min(T, M + 2 * volatility_ticks)`. Return an amendment only if at least one level changes. Convert offset `x` back to ticks with `entry_ticks + d * x`.

[OWNER] The monetary result has these fields.

- [OWNER] `realized_gross_cents` is the position's realized gross amount. `realized_net_cents` subtracts its realized costs.
- [OWNER] `unrealized_gross_cents` is `q * M * 1250` and `unrealized_net_cents` is that amount minus `q * 2 * c`. Use zero for both if flat. The open marked net amount includes the paid entry side and an estimated exit-side commission and fee. Stop stress slippage and gap are exclusive to the remaining risk calculation. These fees do not repeat any costs on already closed contracts.
- [OWNER] `gross_pnl_cents` sums realized and unrealized gross. `net_pnl_cents` sums realized and unrealized net.
- [OWNER] `remaining_risk_cents` is the specified stress loss at the proposed stop on amendment, at the active stop on `unchanged`, `exit_touched` or `risk_budget`, and zero on confirmed `flat`. A blocked amendment can report active risk above budget. On `protection_mismatch`, the six P&L amounts are available from the market and position, while remaining risk is null. On `session_closed`, `missing_snapshot`, `sequence_gap`, `missing_state` or `stale_state`, all seven monetary amounts are null.

## Output strings and precedence

[OWNER] Return exactly the seven monetary fields above and five additional fields: `action`, `reason`, `amend_qty`, `stop_ticks`, `target_ticks`. Only `action` and `reason` have string values. Their entire allowed vocabulary and pairings are below. Select the **first matching row**, which sets precedence whenever conditions coincide. The success label after recovery is the same as for the corresponding ordinary decision.

| `reason` | `action` | Condition |
| --- | --- | --- |
| `session_closed` | `block` | No session interval contains the decision. |
| `missing_snapshot` | `block` | No eligible snapshot exists. |
| `sequence_gap` | `block` | The eligible suffix is discontinuous. |
| `missing_state` | `block` | At least one group is null after replay. |
| `stale_state` | `block` | At least one group is stale. |
| `protection_mismatch` | `block` | The position and acknowledged protection do not reconcile. |
| `flat` | `hold` | The reconciled position is flat. |
| `exit_touched` | `block` | An active exit is touched or crossed. |
| `risk_budget` | `block` | The computed new stop must be closer than one tick below the mark in favorable-direction coordinates. |
| `unchanged` | `hold` | Both proposed levels equal the active levels. |
| `adjusted` | `amend_pair` | At least one level changes and every preceding gate passes. |

[OWNER] Only for `adjusted`, use `amend_qty = q` and return the new stop and target levels as integers. On every other path return integer zero for `amend_qty` and null for both levels. A `hold` or `block` sends no order instruction.

## Grading and invariant witnesses

[OWNER] The entire answer must be exactly one ```python fenced block containing a module with the `manage(data)` API. Use plain dicts, strings, integers, and None for the result. The module runs offline with the data passed in memory. No filesystem, environment, network, process creation, or reflection. The grader compares the complete result in every fixture, runs the candidate in a wall-clock-limited subprocess, and requires every assertion to pass. The risk-critical assignment has an 8192-token budget and a 300-second grader timeout. Reference grading must finish in under 60 seconds. Candidate modules can use the built-ins without imports. The sandbox permits only absolute imports from restricted versions of `__future__`, `bisect`, `collections`, `dataclasses`, `enum`, `functools`, `heapq`, `itertools`, `operator`, and `typing`. These modules expose selected public names only. Imports from other modules, including `copy` and `math`, are rejected. Attribute access to `.format` or `.format_map` is rejected even in unused code. The built-in `format(...)` is allowed.

- [OWNER] `failsafe_on_stale_or_unknown` — `late_reconciliation_cannot_repair_gap` detects m1, which uses a retransmission received after the decision.
- [OWNER] `position_reconciliation` — `partial_fill_leaves_oversized_stop` detects m2, which checks price and side but overlooks the remaining quantity on each order.
- [OWNER] `no_risk_budget_violation` — `break_even_shortcut_exceeds_budget` detects m3, which treats a stop exactly at entry as zero remaining risk.

Each declared invariant has a tagged mutant rejected by a risk fixture.

- [OWNER] `failsafe_on_stale_or_unknown` with `m4`. `stale_protection_with_fresh_market` detects an amendment that exempts protection from freshness checks.
- [OWNER] `position_reconciliation` with `m5`. `partial_fill_leaves_oversized_target` detects an amendment that checks the stop quantity alone.
- [OWNER] `no_risk_budget_violation` with `m6`. `budget_one_cent_below_two_contracts_at_entry` and `sub_fee_budget_needs_signed_floor` detect a stop that exceeds the budget after rounding per-contract funds up.

## Provenance

- Q15 has a register row in `EVIDENCE-REGISTER.md`: it is VERIFIED on E03 for the cost model (stops 8/12 and 1.0 tick round-trip cost) and DR100 three-contract execution work. This task reuses the cost model shape and treats ES contract economics as `[EXCHANGE]`; integer-cent accounting, the 1250-cent tick value and the risk-budget formulas are `[OWNER]`.
- E03 `label_outcomes.py` uses float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and has no integer-cent accounting. It is cited for the existing cost-model concepts only; integer-cent arithmetic is an `[OWNER]`/`[EXCHANGE]` requirement, never an E03 capability.
- DR100 three-contract execution work is the established context for partial exits and remaining-contract accounting; the protective-pair protocol itself is new `[OWNER]` synthetic contract.

## Boundaries

- `[EXCHANGE]` One outright ES tick is 1250 cents per contract and four ticks are one point, per CME E-mini S&P 500 contract specifications.
- `[OWNER]` The synthetic input protocol, session half-open bounds, freshness limit, reconciliation rules, integer-cent P&L, gap buffer, budget inequality, precedence table and output vocabulary are defined by this specification.
- `[VENDOR]` No vendor order-routing, atomicity or acknowledgement behaviour is modelled; venue atomicity, actual fills and emergency order submission are outside this API.
- `[EMPIRICAL]` The gap buffer is an owner-defined stress scenario, not a measured worst-case execution distribution.
- `[HYPOTHESIS]` No profitability, market impact or worst-case slippage claim is made.
