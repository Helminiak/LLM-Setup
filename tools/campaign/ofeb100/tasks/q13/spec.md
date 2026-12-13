# Q13 — Qualify an ES entry from conflicting or incomplete evidence

[OWNER] Implement `qualify(data)`, a pure Python function for one decision on a synthetic outright ES stream. Reconstruct causally available evidence, distinguish abstention from valid no-entry, and size an entry only when the directional evidence agrees and the risk budget permits it.

[EXCHANGE] One outright ES tick is 1250 cents per contract and four ticks are one point. Source: [CME E-mini S&P 500 contract specifications](https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs).

[OWNER] Prices are signed integer outright ticks relative to the fixture's zero reference. Quantities are integer contracts and money is integer cents. All calculations use integers. These data formats, thresholds, and outcomes define the benchmark policy. They make no claim about predictive performance, order routing, fills, or exchange or vendor message semantics. No vendor specification is needed for this synthetic API.

## Input and time

[OWNER] The input dict contains `decision_time_ns`, `sessions`, `events`, and `limits`. Times are integer UTC nanoseconds. Each session is a dict with integer `id`, `open_ns`, and `close_ns`. IDs are unique, and intervals are disjoint and include the open and exclude the close. The supplied UTC bounds already reflect any DST offset shift. Select the interval containing the decision time.

[OWNER] An event has integer `session` (session ID), integer `seq` (nonnegative), string `kind` (exactly `snapshot` or `delta`), integer `event_time_ns`, integer `recv_time_ns`, and dict `groups`. Only use events for the selected session whose event time is inside it and whose event time and receive time are both at or before the decision time. Source time can exceed receive time due to synthetic clock skew. Input and receipt order can differ from sequence order. Duplicate events of the same kind and sequence agree except for receive time. Apply each once.

[OWNER] A snapshot contains all four groups and includes changes through its `seq`. Start from the eligible snapshot with the greatest sequence. Ignore deltas at or below its sequence. The distinct eligible delta sequences above it must run consecutively from snapshot sequence plus one through the largest eligible delta sequence. A missing interior sequence blocks the decision until the delta or a covering snapshot is eligible. No eligible deltas above the selected snapshot is a valid empty suffix. Replay in increasing sequence. Each mentioned group replaces the entire previous group, and each unmentioned group stays as it was.

[OWNER] The four group names and payloads follow. Each value can be null (including a null replacement) or a dict with the listed integer fields and `observed_ns`, the UTC source time of that observation, no later than the containing event time. No fields inside a non-null group are optional. A snapshot can repeat older observations. At the decision, a group is stale if decision time minus its `observed_ns` is strictly greater than `limits.max_age_ns`. The exact age limit is usable.

- [OWNER] `trend` has signed `trend_ticks`.
- [OWNER] `flow` has nonnegative `buy_qty`, `sell_qty`, and `unknown_qty`, all aggregated upstream over the same synthetic evidence window.
- [OWNER] `market` has `bid_ticks`, `ask_ticks` (ask at least bid), and nonnegative `volatility_ticks`.
- [OWNER] `account` has signed `position_qty`, nonnegative `working_entry_qty`, and nonnegative `used_risk_cents` already reserved against the total limit.

[OWNER] The nonnegative integer fields in `limits` are `max_age_ns`, `max_entry_qty`, `risk_limit_cents`, `commission_cents_per_contract_side`, `fee_cents_per_contract_side`, `entry_slip_ticks`, and `stop_slip_ticks`. Inputs obey the stated types and constraints. No malformed-input interface is required.

## Qualification and exact sizing

[OWNER] Trend votes long at `trend_ticks >= 3`, short at `trend_ticks <= -3`, and neutral otherwise. For flow, set `delta = buy_qty - sell_qty`, `low = delta - unknown_qty`, and `high = delta + unknown_qty`. Flow votes long if `low >= 4`, short if `high <= -4`, and neutral if `low > -4` and `high < 4`. All other intervals are ambiguous. These comparisons include the interval endpoints. Unknown aggressor direction is unobservable, so use the interval even when the observed trades alone cross a threshold.

[OWNER] Size only when both votes are directional and agree. Let `direction` be +1 for long and -1 for short. The proposed entry reference is the ask on a long and the bid on a short. Let `distance = max(3, volatility_ticks)`; the proposed stop is `entry_ticks - direction * distance`. The entry reference and stop are pre-slippage levels. Per-contract risk is `1250 * (distance + entry_slip_ticks + stop_slip_ticks) + 2 * (commission_cents_per_contract_side + fee_cents_per_contract_side)`. Slippage is counted once per specified leg and each fee is charged once per side. Available risk is `max(0, risk_limit_cents - used_risk_cents)`. Proposed size is the lesser of `max_entry_qty` and available risk divided by per-contract risk with integer floor. `risk_cents` is proposed size times per-contract risk, an incremental reservation for the entry proposal. There is no fill or P&L in this API.

## Output strings and precedence

[OWNER] Return exactly the fields `decision`, `reason`, `entry_ticks`, `stop_ticks`, `qty`, and `risk_cents`. The only string-valued result fields are `decision` and `reason`. Their entire allowed vocabulary and pairings are in the table. Test the rows from top to bottom and return the **first matching row**. This order applies when multiple reasons could hold. An ordinary success and a success after recovery both use `qualified`.

| `reason` | `decision` | Condition |
| --- | --- | --- |
| `session_closed` | `no_entry` | No interval contains the decision. |
| `missing_snapshot` | `abstain` | No snapshot is eligible. |
| `sequence_gap` | `abstain` | The eligible suffix is discontinuous. |
| `missing_state` | `abstain` | At least one group is null after replay. |
| `stale_state` | `abstain` | At least one group is stale. |
| `not_flat` | `no_entry` | Position or working entry quantity is nonzero. |
| `wide_spread` | `no_entry` | Ask minus bid exceeds 3 ticks. |
| `ambiguous_flow` | `abstain` | The flow interval is ambiguous, even if trend is neutral. |
| `conflicting_evidence` | `no_entry` | Both votes are directional and they oppose each other. |
| `no_confirmation` | `no_entry` | At least one vote is neutral. |
| `risk_budget` | `no_entry` | Agreed directional votes yield size zero, including an entry cap of zero. |
| `qualified` | `enter_long` or `enter_short` | Size is positive. The common vote determines the exact direction. |

[OWNER] For `qualified` return the computed levels, contracts, and cents. For every other row the two levels are null and `qty` and `risk_cents` are integer zero. These zeros describe the absent proposal.

## Grading and invariant witnesses

[OWNER] The entire answer must be exactly one ```python fenced block containing a module with the `qualify(data)` API. Use plain dicts, strings, integers, and None for the result. The module runs offline with the data passed in memory. No filesystem, environment, network, process creation, or reflection. The grader compares the complete result in every fixture, runs the candidate in a wall-clock-limited subprocess, and requires every assertion to pass. The risk-critical assignment has an 8192-token budget and a 300-second grader timeout. Reference grading must finish in under 60 seconds. Candidate modules can use the built-ins without imports. The sandbox permits only absolute imports from restricted versions of `__future__`, `bisect`, `collections`, `dataclasses`, `enum`, `functools`, `heapq`, `itertools`, `operator`, and `typing`. These modules expose selected public names only. Imports from other modules, including `copy` and `math`, are rejected. Attribute access to `.format` or `.format_map` is rejected even in unused code. The built-in `format(...)` is allowed.

- [OWNER] `no_entry_invalid_state` — `unreceived_gap_delta` detects m1, which relies on source time and trades across an unrepaired gap.
- [OWNER] `failsafe_on_stale_or_unknown` — `flow_vote_changes_with_unknowns` detects m2, which treats unknown aggressor volume as zero.
- [OWNER] `no_risk_budget_violation` — `costs_reduce_size_at_exact_boundary` detects m3, which sizes before adding costs and slippage.

Each declared invariant has a tagged mutant rejected by a risk fixture.

- [OWNER] `no_entry_invalid_state` with `m4`. `nonzero_long_position_blocks_entry` and `nonzero_short_position_blocks_entry` detect an entry that ignores signed position quantity.
- [OWNER] `failsafe_on_stale_or_unknown` with `m5`. `stale_account_with_fresh_signals` detects an entry that exempts the account from freshness checks.
- [OWNER] `no_risk_budget_violation` with `m6`. `used_risk_over_limit` detects a negative entry size when available risk is left unclamped.
