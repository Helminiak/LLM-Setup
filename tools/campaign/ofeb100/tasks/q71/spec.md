# Q71 | Reconnect with open exposure

## Provenance

[OWNER] Local register entry for Q71 (partial). E10 is the lifecycle reference
(EVIDENCE-REGISTER.md, bridge evidence/p1-rc2/vectors.json, snapshot group
10 including snapshot-ready-interleave and snapshot-wrong-instrument).
Those protocol tests do not establish account recovery semantics. E08 and
E01 (evidence/FLOW42-MATRIX.md, exporter section) describe trade attribution.
A market print cannot certify our account state here. Reuse the point-in-time
discipline of E02 (evidence/flow_engine.py, feed and on_mbo), with a separate
account stream that retains controls. Reuse E03's one-tick round-trip cost
(evidence/label_outcomes.py, COST). This exercise adds an explicit recovery
barrier, FIFO reconciliation and an independent emergency latch.

[EXCHANGE] Use 1250 cents per ES outright tick per contract per BASELINE.md
and https://www.cmegroup.com/markets/equities/e-mini-sandp500/specs.

## Boundaries

[OWNER] All rules below are synthetic for one instrument and one outstanding
order. [VENDOR] No Rithmic wire mapping, broker sequencing guarantee or
platform timing is asserted or required. [EMPIRICAL] No observed latency
or holdout data is used. [HYPOTHESIS] No prediction is graded. Session
calendars, corrections outside snapshots and actual order submission are
outside scope.

## Submission [OWNER]

Return only one fenced ```python block defining reconcile(data). Use Python
builtins only, integer arithmetic, no I/O or environment access. Each call is
independent, including repeated calls in one process. Return a plain dict
with exactly the keys specified below. All numbers are integers, never bool. All prices are positive ticks above zero.

## Replay [OWNER]

data has decision_time_ns, initial, events. Each event has kind, event_time_ns
and unique recv_time_ns (nonnegative nanoseconds, event time <= receipt).
Process only recv_time_ns <= decision_time_ns in ascending receipt order,
regardless of input order. Event time matters only for mark age. Never expire
reports or controls. Start online and reconciled in epoch 0, no halt or mark.

initial and each snapshot's state have these fields:
* seq is the last included account report sequence (nonnegative).
* lots is a FIFO list of entry prices in ticks, one per open contract.
  side is 1 long, -1 short, 0 iff empty.
* realized and fees are cumulative gross realized cents and cumulative
  costs in cents, including opening fees.
* working is unsigned unfilled quantity. pending is 1 if cancellation
  requested and still outstanding, otherwise 0.

Event kinds and extra fields are exhaustive:
* down starts a new epoch (increment by one), takes the link offline and
  invalidates reconciliation. up restores transport only. These alternate.
  Retain the provisional ledger, reports, mark and halt across both.
* snapshot has epoch and state. Accept only while online for the current
  epoch, at or above the last accepted snapshot seq (initial counts as a
  snapshot), even if behind locally applied reports. Each accepted snapshot
  certifies this epoch and REPLACES every ledger field through its seq,
  including at equal seq. Replay all known reports strictly above that cut
  in sequence order, including those received before the snapshot.
  Ignore other snapshots. Later down requires fresh certification.
* fill, request and ack are account reports with positive global seq.
  Identical retransmissions count once. Reports through the authoritative
  cut are already covered. Apply the contiguous prefix above it even offline,
  buffering beyond holes. A later report or snapshot can repair a hole.
  request sets pending to 1. ack zeros working and pending. A fill has
  signed nonzero qty (buy positive) and price in ticks. Reduce working by
  abs(qty), clearing pending at zero. A request does not prevent a fill.
  Charge 625 cents per contract filled once. For each unit opposite to
  current inventory remove the oldest lot and add old side times
  (price minus entry) times 1250 to realized. Append any opening units at
  price with the fill side. Inputs yield legal order quantities on each
  applied prefix.
* halt and release each have token. Halt tokens strictly increase from
  positive values. A halt latches its token. Only a release equal to the
  active token clears it, including offline. No snapshot clears a halt.
* mark has price in ticks. Keep the last received mark. Fresh means
  decision_time_ns minus its event_time_ns <= 100.

## Result [OWNER]

Report the best contiguous ledger even when provisional. Return seq, working,
pending, realized, fees as defined above, plus:
* position = side times lot count. average = [sum of entry ticks, count]
  unreduced, or [0,1] flat.
* unrealized = side times sum of (fresh mark minus entry) times 1250.
  Flat yields 0. Open without fresh mark yields None. gross = realized +
  unrealized and net = gross minus fees, both None if unrealized is None.
* risk = abs(position) + working in contracts (conservative exposure bound
  on this ledger, no netting). It is provisional during recovery.
* gate for new entries is the first applicable string in priority order:
  "HALT" while latched, "OFFLINE" while down, "SYNC" without certification,
  "GAP" if any report remains buffered beyond a hole, "CANCEL" if pending,
  "STALE" without a fresh mark even flat, else "READY". Only READY permits
  entry. A block never suspends accounting or control processing.
