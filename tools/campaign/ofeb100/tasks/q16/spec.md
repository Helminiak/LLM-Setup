# Q16 | Can the next scale-in fit?

## Provenance

[OWNER] EVIDENCE-REGISTER.md Q16 (PARTIAL) supplies the three-contract campaign.
E03 evidence/label_outcomes.py lines 17–48 supplies the one-tick round-trip
cost. Despite the register's partial-exit shorthand, outcome returns on the
first stop, target or horizon. FIFO scale-outs, order reservations and the
portfolio gate below are synthetic additions. E02 flow_engine.py feed and
on_trade inform incremental replay only. We use receipt time and retain controls.
E01 FLOW42-MATRIX.md is context only. No detector output is an oracle.

[EXCHANGE] ES outright tick value is 1250 cents per contract per BASELINE.md
and https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs .

## Boundaries

[OWNER] All instructions and examples below define this synthetic interface.
[VENDOR] No wire format, lifecycle timing or commercial equivalence is asserted.
[EMPIRICAL] No market sample or holdout is used.
[HYPOTHESIS] Profitability and actual gap size are unknown and ungraded.
Risk is a scenario reserve, not a maximum loss. This single-session ledger
has no aggressor, trade bust, session rollover or price prediction inputs.

## Submission

[OWNER] Return only one fenced block opening with ```python and closing with
```. Define campaign(data) in pure Python with no imports, I/O, environment
access, processes or external state. Use integer arithmetic throughout.
Each input is independent and called twice in one module. Both calls must
match exactly. Risk-critical, 8192 tokens, 300 s grader budget.

## Ledger

[OWNER] data has decision_time_ns, events, target (0 or 1), add (positive
contracts), cap (gross contracts), budget (cents), and stops (two prices in
campaign order, effective at decision). Prices are integer ES ticks relative
to 5000 index points. Campaign 0 is long (+1), 1 short (-1). Start flat,
connected, released, without a mark. Use only recv_time_ns <= decision_time_ns,
ascending by receipt, breaking ties by input order. Every event has integer
event_time_ns <= recv_time_ns and kind. Only mark uses event_time_ns for age.
Inputs are valid. Apply even old reports and controls, including while inhibited.

[OWNER] Execution events have positive seq. Starting at zero, ignore seq <=
highest applied. A jump over missing numbers latches uncertainty but still
apply the report and advance highest. Reports remain applicable to the local
ledger. Only sync clears uncertainty. Execution kinds and extra fields follow.

- order has id, c (campaign), qty and price. Reserve this unique entry order.
- fill has id, qty and price. Transfer that quantity from pending to open
  at actual fill price. Delete exhausted orders. Append lots in receipt order.
- cancel has id. Request only, so the entire remainder can still fill.
- ack has id. Remove any remaining reservation, including after a race.
- exit has c, qty and price. Close oldest open contracts there first (FIFO).
  Never reduce pending size. No overfills or reversals occur.

[OWNER] Non-execution events have no seq and apply in receipt order.

- down latches uncertainty. sync supplies through (at least highest), lots
  (two oldest-first lists of individual entry prices), orders (list of
  remaining order objects with id,c,qty,price), realized and costs (cumulative
  cents). Replace those four ledger fields, set highest to through and restore
  certainty. Never reset emergency or mark on sync.
- halt inhibits until release. Repeated controls are idempotent.
- mark carries price. Last received wins even if older. A mark is stale
  when decision_time_ns minus its event_time_ns exceeds 10 ns.

## Decision and exact return

[OWNER] Return a dict with exactly the following keys. Except for reason,
values are integers, integer lists or the specified nulls (Python None).
Report the local ledger even if uncertain. The proposal never mutates it.

- open and pending are two-element unsigned counts by campaign. exposure
  is their four-count sum, without offset. basis is two [sum of open entry
  ticks, open count] pairs, unreduced, [0,0] when empty.
- realized sums direction times (exit minus entry) times 1250 per closed
  contract before fees. costs accumulate 625 cents per contract on each
  filled side (all-in, fill prices already include slippage). unrealized
  uses the mark instead of exit for open lots. gross = realized + unrealized,
  net = gross minus costs. With a missing or stale mark, unrealized, gross,
  net and projected are null even when flat.
- risk sums over every open and pending contract using entry or reserved
  order price p. Each contributes 1250 * (max(0, direction * (p - stops[c]))
  + 1) plus 625 for open or 1250 for pending. The extra tick reserves for
  a gap even at break-even. Paid fees are excluded. projected is risk plus
  add pending contracts at the fresh mark in target. No profit offsets.
- reason is the first applicable string in this order. "halt" if inhibited,
  "unknown" if uncertain, "stale" if missing or stale mark, "campaign" if
  target open + target pending + add exceeds 3, "exposure" if exposure + add
  exceeds cap, "budget" if projected exceeds budget, otherwise "allow".
  Compute metrics even on rejection.

[OWNER] Example with one long at 100, stop 100, mark 102, no other exposure,
and one proposed long gives risk 1875, projected 6875, unrealized 2500 and
net 1875 given only the entry fee. Equality at either aggregate limit passes.
