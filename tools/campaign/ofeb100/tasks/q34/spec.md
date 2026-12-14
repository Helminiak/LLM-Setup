# q34 — Drawdown override of a strong ES signal

## Candidate contract

[OWNER] Write a pure function `assess_increase(case)` for a single ES outright account.
A strong market signal requests an increase. The drawdown control can suppress it even when the signal
qualifies. Preserve the confirmed protective stop and distinguish policy suppression from a market-data
reason. This is a decision API. An approved quantity has no execution or stop side effects.

[OWNER] Return exactly one fenced ```python block containing a standalone Python 3 module with this
API and no surrounding text. Use exact arithmetic. The grader supplies ordinary JSON-shaped
Python objects and expects an ordinary dict with the exact fields and types below. It calls the API
twice with equal fresh inputs in the same process and checks both returns. Permitted imports
are bisect, collections, copy, dataclasses, decimal, enum, fractions, functools, heapq, itertools,
json, math, operator, re, statistics and typing. Treat inputs as the only source of data.
Filesystem, environment, network and subprocess access are forbidden. Do not mutate the input.

### Inputs and ordering

[OWNER] Each case has integer `decision_time_ns`, nonnegative `max_age_ns`, positive
`trip_cents`, integer `min_score` (0 through 100), positive `request_qty`, and
`checkpoint`, `mark_ticks`, `peak_cents`, `events`. All numeric quantities, ticks, times,
sequences, scores, stop IDs and money are integers. Prices are ticks relative to an arbitrary reference.
Start unlatched and without any signal or recovery authorization.

[OWNER] The starting `checkpoint` has `seq`, FIFO `lots` (list of `[signed_qty, entry_ticks]`
pairs all of one sign, or empty), cumulative `realized_gross_cents`, cumulative `cost_cents`,
`exit_leaves` (nonnegative remaining contracts on a single ordinary exit order) and `stop`
(null if flat, otherwise `{"id": int, "trigger_ticks": int, "qty": int}` with quantity equal to
the absolute position). The request increases the current side, or opens long when flat. Quantity of
an ordinary exit and protective stop is unsigned. Positive position means long, negative means short.

[OWNER] Replay events in ascending `recv_time_ns` with list order breaking ties. Process only events
received at or before `decision_time_ns`. Event age is receive time minus event time for marks and
decision time minus event time for signals. Every event has `event_time_ns` and `recv_time_ns`, with
event time at or before receipt. No age limit applies to execution reports or controls.

| Event `kind` | Additional fields and effect |
| --- | --- |
| `mark` | `price_ticks`. Adopt only if age at its receipt is at most `max_age_ns`. |
| `signal` | `score` from 0 through 100. Store the last received signal, including a stale or weak one. |
| `fill` | `seq`, positive unsigned `qty`, `price_ticks`. Close this many contracts against the ordinary exit order, whose leaves decrease by `qty`. Remove that quantity from the confirmed stop through the synthetic position-linked bracket rule. |
| `cancel_request` | No extra fields. Ordinary exit cancellation intent. Keep its leaves. |
| `cancel_ack` | `seq`. Set ordinary exit leaves to zero. |
| `reconcile` | `checkpoint`. If its sequence is at least the last covered sequence, replace position, realized gross, costs, exit leaves and stop with this checkpoint, and adopt its sequence. Equality permits authoritative correction. Record that reconciliation has occurred since the latest trip if already latched. Older checkpoints have no effect. |
| `trip` | No extra fields. Latch immediately and clear the reconciliation flag, even if already latched. |
| `release` | No extra fields. Clear the latch only if currently latched, a reconcile has been applied since the last latch activation or explicit trip, and current drawdown is strictly below `trip_cents`. Successful release consumes the flag. |

[OWNER] Fills and cancel acknowledgements apply only when `seq` strictly exceeds the last covered
sequence and advance it. Snapshots already include accounting through their watermark. Fixtures
guarantee valid applied quantities and no unseen gaps other than what a snapshot covers. Fills can race
with cancellation. A cancellation applies only to the ordinary exit. A fill preserves the confirmed
stop's ID and trigger and reduces stop quantity by exactly the closed contracts, clearing it when flat.
No decision path cancels, widens, duplicates or resizes the confirmed stop in response to the proposal.

### Arithmetic and decision

[EXCHANGE] One ES point is 5000 cents, an outright tick is 1250 cents and a calendar-spread tick is
250 cents. This task uses the outright. [OWNER] For each closed contract, consume the oldest lot,
realizing `1250 * side * (fill_price_ticks - entry_ticks)`. Charge 625 cents once per executed
contract. A 1250-cent round trip is the fixture cost, and execution prices already include slippage.
Unrealized gross is `1250 * sum(signed_lot_qty * (mark_ticks - entry_ticks))`. Gross equals
realized plus unrealized, and net equals gross minus cumulative cost.

[OWNER] Net is the equity used by this simplified control. On the starting checkpoint and after
each applied mark, fill or reconcile, raise the peak to the greater of its old value and current net.
Drawdown is peak minus net. Drawdown greater than or equal to `trip_cents) latches the control.
Clear the reconcile flag on each transition into the latched state from a loss, or on every explicit
`trip`. Subsequent over-threshold evaluations while latched leave the flag intact. A recovery in
equity alone never releases the latch. Signal strength never changes the peak or latch.

[OWNER] Return exactly these keys:

| Key | Value |
| --- | --- |
| `signal_state` | `"absent"` if no eligible signal event was received, else `"stale"` if its age at decision exceeds `max_age_ns`, else `"weak"` if its score is below `min_score`, else `"qualified"`. Age and score equality qualify for their respective checks. |
| `decision` | `"suppressed_by_policy"` if latched (even with absent, stale or weak market data), else `"market_absent"` for absent, `"market_stale"` for stale, `"market_weak"` for weak, or `"approve"` for qualified. |
| `approved_qty` | `request_qty` on `"approve"`, otherwise 0. |
| `latched` | Boolean current latch. |
| `peak_cents`, `drawdown_cents`, `mark_ticks` | Current peak, drawdown and mark, respectively. |
| `position`, `exit_leaves`, `stop` | Confirmed signed position, remaining ordinary exit size, and confirmed stop in input schema. Use null for no stop. |
| `average_entry_ticks` | Null if flat, otherwise `[sum(abs(qty) * entry_ticks), abs(position)]` without reducing the pair. |
| `realized_gross_cents`, `unrealized_gross_cents`, `gross_pnl_cents`, `cost_cents`, `net_pnl_cents` | Current ledger values from the arithmetic above. |
| `stop_risk_cents` | 0 if flat, otherwise `stop.qty * (1250 * max(0, side * (mark_ticks - stop.trigger_ticks)) + 625)`, where side is +1 for long and -1 for short. |

[OWNER] There are no other output strings. Use `None` for JSON null. The stop risk metric is a
mark-to-trigger distance plus exit costs. The model leaves price gaps and additional slippage unpriced.

## Provenance

- No Q34 row exists in `EVIDENCE-REGISTER.md`; the register's Q-table covers Q01–Q20 only. Reuse and gap are
  stated inline here.
- [OWNER] E03 is the register's capital-constraints baseline. `evidence/label_outcomes.py`,
  `COST` and `outcome`, supply the research net-cost convention of one outright tick per
  round trip. The fixture splits that cost equally across sides. It adds a live-style equity
  ledger, an emergency latch and controlled recovery.
- [OWNER] E02 `Engine.emit` and `Engine._combo_on_accept` in `evidence/flow_engine.py`
  inform the separation of a time-stamped market signal from its downstream consumer. The assignment
  uses a synthetic input score independent of E02's signal logic. E10 is register context for
  reconciliation. Its bridge vectors are unavailable in the local packet.
- [VENDOR] E01 and E05 describe available signal tooling. Neither supplies this policy's trip threshold,
  rearm conditions or protective order behavior.

## Boundaries

- [EXCHANGE] ES monetary units come from the CME Group ES contract specifications recorded in
  `BASELINE.md`. [CME Group ES contract specifications](https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs)
- [VENDOR] Vendor signal mapping, broker wire fields and platform stop implementation are outside
  the interface.
- [OWNER] The thresholds, latch, controlled release, age checks, costs and linked stop are
  synthetic assignment policy.
- [EMPIRICAL] All scored data are synthetic. No historical signal strength or realized risk
  distribution is graded.
- [HYPOTHESIS] A high signal score is a scenario premise. Predictive edge and actual gap losses
  are outside the scored contract.

## Acceptance

[OWNER] Risk-critical. `emergency_inhibition` covers the drawdown gate, latching and release,
`partial_fill_correctness` covers confirmed exit leaves and stop quantity after fills and replay,
and `failsafe_on_stale_or_unknown` covers market freshness and attribution. Budget is 8192 model
tokens and 300 seconds for the runner check.

[OWNER] The boundary triplets cover the trip and release thresholds in cents, execution report
sequences, signal age and score. Other fixtures exercise FIFO realized and unrealized P&L, exact cents
beyond binary floating point precision, a short-position cancel/fill race and reconnect recovery.
Case metadata identifies each regression probe's target and per-case verdict.

[OWNER] The shipped mutants are author-written regression probes. A3 independent mutant authorship
and A7 independent challenge remain pending.
