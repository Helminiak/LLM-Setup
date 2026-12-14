# Q65 · Who can reopen the entry gate?

## Provenance

[OWNER] No evidence-register Q-row exists for Q65: the register's assignment
table (EVIDENCE-REGISTER.md section 2) has rows for Q01–Q20 only, and no row is
invented for Q65; reuse and gap are stated inline here. Reuse E02
(`flow_engine.py`, feed and point-in-time design) for causal processing, here
by receipt time; no engine field or capture format is asserted. Reuse E03
(`label_outcomes.py`, COST) for the one-tick round-trip cost discipline only;
E03 works in float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and has no
integer-cent accounting, so integer-cent arithmetic and the 1250-cent tick
value are `[OWNER]`/`[EXCHANGE]` campaign rules, not an E03 capability. E01
(`FLOW42-MATRIX.md`, Auction Engine) is background on signal coverage only;
E05 (`THEORY_OF_OPERATION.md`) is background context only; E10 in the register
motivates reconnect testing only. None of these artifacts supplies release
credentials, authority policy or kill-switch semantics — that is the gap. This
exercise adds a synthetic incident counter, release checks and reconciliation
gate under ACCEPTANCE-STANDARD A3–A5.

## Boundaries

[EXCHANGE] ES outright tick value is 1250 cents per contract per BASELINE.md
and https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs .
[VENDOR] No bridge wire format, commercial control or timing is asserted.
[EMPIRICAL] No measured thresholds or holdout data are used.
[HYPOTHESIS] No predictive or profitability claim is scored.
[OWNER] All remaining rules, roles, clocks, event shapes and fees are synthetic.
One session, one account. No order routing, credential verification, trade
corrections, missing fills, price forecasting or exposure limits.

## Contract [OWNER]

Return only one ```python fenced block defining audit(data) in Python 3.
Use integer arithmetic only. No I/O, environment access, subprocesses or
network. Each call is independent, including repeated calls in one module.

Input is a dict with decision_time_ns, mark and events. Mark is a supplied
accounting valuation in ticks, independent of trade permission. All prices
are integer ticks relative to the same fixed session reference. Every event
has kind, event_time_ns and recv_time_ns (integer nanoseconds on one clock,
event <= receipt). Process only receipts <= decision_time_ns in increasing
receipt order, breaking ties by original list order. Input may be shuffled.
Start connected, reconciled, flat, with no working quantity, no quote, no
kill, epoch zero and all counters zero. Apply these kinds with the indicated
additional integer fields. No others occur.

* kill increments epoch and latches inhibition even if already killed.
  Every kill receipt is a new incident. Never expire a kill or clear it
  through a quote, automatic cancellation, flattening or reconnect.
* release carries epoch and role (0 strategy, 1 operator, 2 risk officer).
  Count one accepted release and clear the latch only if currently killed,
  role 2, epoch exactly current, reconciled, flat and working quantity zero
  at receipt. Otherwise count one denied release and discard it permanently.
  No quote required. Epoch survives release. Receipt order is authoritative
  even for delayed controls.
* down makes reconciliation unknown. sync carries position and working,
  an authoritative comparison after reconnect. Set ready to 1 exactly if
  both match the current ledger, else 0. Only a matching sync restores
  readiness. Never overwrite the ledger or clear inhibition on sync.
* order carries qty, the positive size of an already accepted order.
  Set working to qty. At most one order works at once. cancel requests
  cancellation with no immediate effect. ack clears the remaining working
  quantity. fill carries id, qty (signed contracts, buy positive, sell
  negative) and price. Apply each distinct fill id once, subtracting
  abs(qty) from working. Identical economic replays can arrive after ack
  or sync. Reports always apply regardless of age, readiness or kill.
  Unique fills fit their order and never cross through flat in one fill.
* quote supplies a heartbeat. Use the greatest received quote event_time_ns.
  Fresh means present and decision_time_ns minus that time <= 100.
  Only quote freshness depends on age.

Use average cost. Adding contracts adds abs(qty)*price to the open basis
in tick-contracts. Closing releases the proportional basis, booking signed
(old position sign) proceeds minus signed released basis. Clear basis when
flat. Inputs guarantee integral remaining basis in tick-contracts after
each fill even when average price is fractional. Multiply by 1250 before
reporting cents. Execution prices include slippage. Charge 625 cents per
contract per side once on each unique fill, inclusive of fees and spread.

Return exactly a dict of these integer fields (flags 0 or 1, never bool).
* epoch, killed (latch), accepted and denied (release counts), ready
  (reconciled), fresh, position (signed), working (unsigned), basis.
* reason is the first applicable code in priority order, 1 killed,
  2 unready, 3 missing or stale quote, 0 otherwise. enter is 1 exactly
  for reason 0. This gate tests new entry permission only.
* realized and unrealized are gross cents on closed and open contracts
  respectively, marking open contracts at mark against their basis.
  gross is their sum, costs the positive cumulative charge, net gross
  minus costs, risk the one-tick adverse move magnitude abs(position)*1250
  in cents, without any claim of maximum loss.

## Scored invariants [OWNER]

* emergency_inhibition tests latch persistence and incident-specific authority.
* failsafe_on_stale_or_unknown tests heartbeat age and readiness precedence.
* position_reconciliation tests exact position and working balance checks
  against the replay-safe ledger, including recovery during inhibition.
