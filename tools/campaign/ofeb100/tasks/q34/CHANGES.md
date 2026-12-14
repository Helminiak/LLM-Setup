# q34 audit repair (2026-12-14)

The recorded round-1 finding was present in the current artefacts: all 34 fixtures
used `trip_cents = 2500`, so a candidate that hard-coded the drawdown trip at 2500
passed every case and the stated variable-threshold drawdown rule was never
exercised.  A probe implementation identical to `reference.py` except for
`drawdown >= 2500` passed all 34 pre-existing expectations.

Applied in place without changing the contract, `spec.md`, `task.json`,
`grader.py` or any pre-existing expected value:

- Added variable drawdown trip cases at 3750 (one below, exact equality, one above),
  a 3750 trip where the old 2500 drawdown is now safe, and a 1000 trip that latches
  a 1500 drawdown below the old constant.  Drawdown is always computed from the
  packet's lots, entry ticks, mark, realized/cost and peak inputs.
- Added variable release-threshold cases at 3750 (below, equality, above), plus an
  automatic loss-triggered trip followed by reconcile and release.
- Added sign and zero-crossing cases: short-side drawdown below/equality/above with
  negative equity, net equity crossing from positive to negative on a mark, a rising
  mark raising the peak and resetting drawdown to zero, and negative short realized
  P&L on a closing fill.
- Added variable `max_age_ns` (25) for both signal staleness and mark adoption on
  both sides of the boundary and at equality, variable `min_score` (55) below/
  equality/above, and variable `request_qty` (7 approved, 9 suppressed).
- Added replay/ordering cases: unsorted event list replayed by `recv_time_ns`,
  equal-receive-time mark ordering and signal ordering resolved by list order.
- Added lifecycle cases: newer reconcile replaces all state including sign, older
  reconcile ignored while unlatched, cancel ack at the watermark is a no-op, newer
  cancel ack zeroes only exit leaves, FIFO partial-lot close, and stop-risk
  distance clamped to zero.

The stated replay order was also not implemented by `reference.py` or
`alt_correct.py` (both iterated the event list without the required stable sort by
`recv_time_ns`).  Both now sort by `recv_time_ns`; existing sorted fixtures are
unaffected and every pre-existing expected value is unchanged.  The old in-process
grader defect from the same review is stale: the shared ST-1 out-of-process harness
replaced it, and the old `RECEIPT.md` `._*` hashes referred to removed AppleDouble
files.

Added targeted mutants m4-m19: hard-coded trip 2500 (m4), strict trip comparison,
release equality/ignore-reconcile, stale/weak equality, hard-coded max_age,
min_score and request_qty, wrong 250-cent tick, approve clearing stop, unsorted
events, reconcile/fill-ack equality, cancel_request clearing leaves, and unclamped
stop risk.  Every stated rule now has a case that catches a breaking implementation.

Not applicable to q34: there is no invalid-input return value in the contract (the
spec defines no extra output string and no invalid input condition); the
`[OWNER]` cost/cents and `[EXCHANGE]` 1250/250 tick attributions were already
correct and unchanged; no Q-numbered register rows are present in the task.

34 -> 68 cases; 3 -> 19 mutants.  The shipped mutants remain author-written
regression probes; independent mutant authorship and A7 challenge remain separate
acceptance steps.
