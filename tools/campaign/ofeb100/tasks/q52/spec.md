# Q52 — Drawdown control that must not be overridden by signal strength

[OWNER] A hard drawdown limit is a capital control. A strong signal may size a request but may never relax the control, may never release an emergency inhibition, and may never convert a breach into a risk-increasing order. Reconstruct the position and its money from an execution ledger, then decide the request.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `control(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `control` twice on fresh copies of each input in one process and compares both calls; a candidate that exits, raises outside the contract, or kills the process does not score.

[OWNER] All numbers are integers. Prices are integer ticks for the packet's leg. Event times are unique positive integers; events may be listed in any order. `events` records are lists whose first two entries are the kind string and time.

[OWNER] Input keys:

- `leg`: `"outright"` or `"calendar_spread"`; any other value is unknown.
- `starting_equity_cents`: account equity before the ledger, integer >= 0.
- `peak_equity_cents`: prior high-water equity, integer >= `starting_equity_cents`.
- `drawdown_limit_cents`: positive integer hard limit.
- `now`: decision time, positive integer.
- `max_mark_age`: non-negative integer seconds; the admissible age of a market observation.
- `signal_score`: integer. Positive proposes a buy, negative proposes a sell, zero proposes nothing. Its magnitude is the signal strength and never changes any limit.
- `request_qty`: non-negative integer contracts requested in the direction of `signal_score`.
- `events`: list of records:
  - `["fill", t, oid, qty, px_ticks, fee_cents]`: execution report. `oid` is a positive integer, `qty` is a non-zero signed integer (`+` buy, `-` sell), `px_ticks` is a positive integer price, `fee_cents` is a non-negative integer. Partial fills are separate records.
  - `["cancel", t, oid]`: cancellation acknowledgement. It never changes position, lots, realised P&L or fees, and never removes or suppresses any fill, before or after it.
  - `["halt", t]`: emergency inhibition. It remains in force until an authoritative release. It is never discarded for age.
  - `["release", t, authority]`: clears inhibition only when `authority` is exactly `"risk_owner"`; any other string is ignored.
  - `["reconcile", t, position, avg_entry_half_ticks, realised_cents, fees_cents]`: authoritative reconnect snapshot. It replaces position, the open cost basis, realised P&L and fees; `avg_entry_half_ticks` is the entry price in half-ticks (1 tick = 2 half-ticks) and is ignored when `position` is 0.
  - `["mark", t, px_ticks]`: market observation. Admissible only when `t <= now` and `now - t <= max_mark_age`. Inadmissible marks are ignored; execution, cancel, halt, release and reconcile records are never age-filtered.
  - Any other kind is ignored.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. Use `tick_cents` = 1250 for `outright` and 250 for `calendar_spread`; never use the outright value for a calendar spread. Prices are integer ticks of the stated leg. One half-tick is worth `tick_cents // 2` cents.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "approved_qty": int, "position": int, "avg_entry_half_ticks": [int, int], "realised_cents": int, "unrealised_cents": int, "fees_cents": int, "equity_cents": int, "drawdown_cents": int, "blocked_by": string}`.

1. If `drawdown_limit_cents <= 0`, `max_mark_age < 0`, `starting_equity_cents < 0`, `peak_equity_cents < starting_equity_cents`, or `request_qty < 0`, return status `"invalid"` with every other number 0, `avg_entry_half_ticks` `[0, 1]`, and `blocked_by` `"invalid"`.
2. If `leg` is neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"` with the same zero fields and `blocked_by` `"unknown_leg"`.
3. Process `events` in ascending time order. Start flat (position 0, no open lots), realised P&L 0, fees 0, not inhibited, no mark.
   - A **fill** is always applied, exactly once, adding its `fee_cents` to `fees_cents` whether it opens, adds, reduces or closes. Contracts that reduce the current position close open lots oldest first (FIFO). Each open lot holds a quantity and a half-tick price: a fill at `px_ticks` has half-tick price `2 * px_ticks`. A closing contract matched to a lot realises, in integer cents: `(2 * px_ticks - lot_half_ticks) * tick_cents // 2` for a long position closed by a sell, and `(lot_half_ticks - 2 * px_ticks) * tick_cents // 2` for a short position closed by a buy. Any quantity beyond the current position opens a new lot on the opposite side. The division by 2 is exact because `tick_cents` is even.
   - A **cancel** has no effect.
   - A **halt** sets inhibited. A **release** clears it only for authority `"risk_owner"`.
   - A **reconcile** sets position to the given value, replaces open lots by one lot of `abs(position)` at `avg_entry_half_ticks` when position is non-zero (none when flat), and replaces realised P&L and fees with the given values.
   - A **mark** updates the reference mark to the latest admissible mark by time. Inadmissible marks never change it.
4. Let `open_qty = abs(position)`. When `open_qty > 0`, let `basis_half = sum(lot_quantity * lot_half_ticks)` over open lots and reduce `avg_entry_half_ticks` to `[basis_half / g, open_qty / g]` with `g = gcd(basis_half, open_qty)`; the reduced fraction is exact and its second element is positive. When flat, `avg_entry_half_ticks` is `[0, 1]`.
5. Unrealised P&L in integer cents: 0 when flat or when there is no admissible mark. Otherwise with `mark_half = 2 * mark_ticks * open_qty`: `(mark_half - basis_half) * tick_cents // 2` for a long position and `(basis_half - mark_half) * tick_cents // 2` for a short position.
6. `equity_cents = starting_equity_cents + realised_cents + unrealised_cents - fees_cents`. `high_water = max(peak_equity_cents, equity_cents)`. `drawdown_cents = high_water - equity_cents`, which is never negative.
7. The proposed signed quantity is `request_qty` if `signal_score > 0`, `-request_qty` if `signal_score < 0`, and 0 if `signal_score == 0`.
8. Decide by this precedence:
   - If inhibited: status `"halted"`, `approved_qty` 0, `blocked_by` `"halt"`.
   - Otherwise, if `open_qty > 0` and there is no admissible mark: status `"no_mark"`, `approved_qty` 0, `blocked_by` `"no_mark"` (unrealised P&L and any mark-dependent fields use rule 5 with unrealised 0).
   - Otherwise, if `drawdown_cents >= drawdown_limit_cents` (equality is a breach): status `"drawdown_breach"`, `blocked_by` `"drawdown"`. A breach permits only risk reduction: if the proposal is opposite in sign to the current position, `approved_qty` is the proposal when `abs(proposal) <= abs(position)` and `-position` (flat only, no flip) when `abs(proposal) > abs(position)`; if the proposal is zero, same sign, or the book is flat, `approved_qty` is 0. A strong signal is never an exception.
   - Otherwise: status `"approved"`, `approved_qty` equals the proposed signed quantity, `blocked_by` `"none"`.
9. `status` takes only `"invalid"`, `"unknown_leg"`, `"halted"`, `"no_mark"`, `"drawdown_breach"`, `"approved"`. `blocked_by` takes only `"invalid"`, `"unknown_leg"`, `"halt"`, `"no_mark"`, `"drawdown"`, `"none"`, matching the branch taken. Precedence among terminal branches is invalid, then unknown_leg, then halted, then no_mark, then drawdown_breach, then approved.

## Provenance

[OWNER] Q52 register entry — E03 `label_outcomes.py` supplies the project's transaction-cost convention of concrete ES tick and round-trip cost values in integer ticks; this task reuses the principle that money is stated in integer cents at a fixed tick value rather than float accumulation. E04 `aggregate.py` supplies the project's causal discipline that an estimate or state uses only records available at the decision time; here that discipline is applied to mark admissibility and to the decision clock. E02 `flow_engine.py` supplies the point-in-time state-machine habit: process the record stream, then read state at one instant. No commercial detector's behaviour is used or implied. The drawdown limit, signal-strength rule, FIFO accounting, reconciliation snapshot and emergency release authority are `[OWNER]` definitions added here; the existing engineering contains no drawdown gate and no benchmark ledger contract.

## Boundaries

[OWNER] All packets, positions, prices, fees, limits and clocks are synthetic. No real licensed market data, marker corpus, discovery or holdout records are used. The grader owns the interface and the risk rule is an owner control on this synthetic algorithm.
[EXCHANGE] ES point value (5000 cents), outright minimum tick (0.25 points = 1250 cents) and calendar-spread minimum tick (0.05 points = 250 cents) follow the CME ES contract specification recorded in BASELINE.md. No other exchange protocol, order-type rule or contract economics is asserted.
[VENDOR] No commercial detector, vendor risk engine or platform lifecycle timing is referenced; no equivalence or superiority is claimed.
[EMPIRICAL] No measured market distribution, fill rate, slippage or observed drawdown frequency is supplied.
[HYPOTHESIS] That a drawdown control improves long-run returns is not graded and is not assumed. This task grades whether the stated control binds exactly and cannot be overridden by signal strength; it does not claim that the limit is optimal or that any signal is predictive.
