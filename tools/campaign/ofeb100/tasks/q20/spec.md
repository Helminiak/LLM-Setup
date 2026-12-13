# Q20 — Flow42/NinjaTrader closed-loop signal, execution, and risk control

## Objective and contract

The candidate implements the pure-stdlib controller described in `task.json`. It is a quantitative
integration ledger: it reconciles authorized signals with execution reports, preserves partial fills,
enforces deterministic position and risk limits, and inhibits execution during an emergency state.
The platform names and all wire fields are synthetic `[OWNER]` integration semantics, not claims about
Flow42, NinjaTrader, or a broker protocol.

## Safety and causality boundaries

Receive time and the event's controller-decision time are causality gates. A causally admitted event
older than the configured age is stale evidence and returns `stale_event`; it is never silently dropped.
This applies equally to emergency stops and fills. An event received after the call decision time is
excluded and cannot extend the admitted sequence. This single rule resolves the old-event/stale-event
boundary without allowing a safety control to vanish.

Duplicate events with the same sequence are counted only when identical. A conflicting same-sequence
event abstains. Sequence gaps require a snapshot immediately before the next event. Snapshot recovery
must carry exact `entry_lots` and `emergency_time_ns`; `average_entry_tick_floor` is a report field,
not sufficient recovery evidence for exact P&L or emergency resumption.

## Accounting boundaries

Entry fills are FIFO lots. Exit fills consume those lots in order and realize integer P&L per lot,
so a non-integral weighted average is never floored before realization. The reported average is the
floor of the remaining lots' weighted entry only.

`price_tick` is the executed price and already includes slippage. Therefore event-stream
`slippage_cents` is not charged a second time and remains the snapshot value; the configured slippage
is reserved once per open contract in remaining-position risk. Commission is charged once per filled
contract. `net_realized_cents` is realized P&L less cumulative commission and slippage fields.

There is no mark input in this contract, so `unrealized_gross_cents` is intentionally removed rather
than assigned a guessed constant.

## Risk invariants

The cases exercise: unauthorized size cannot increase, risk budget cannot be exceeded, execution replay
cannot duplicate, a position cannot reverse without flattening, partial fills reconcile exactly, position
and target limits are deterministic, stale or unknown evidence fails safe, and emergency inhibition cannot
be bypassed. The active-position risk formula is the sum of lot stop risk plus projected commission and
slippage for the remaining position.

## Missing vendor specification

The real platform order lifecycle, reconnect semantics, and broker acknowledgement contract remain
unspecified. They are outside this synthetic owner-defined contract and are not inferred by the grader.
