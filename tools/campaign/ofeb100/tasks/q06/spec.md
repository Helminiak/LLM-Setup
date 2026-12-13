# Q06 — liquidity sweeps versus cancellations and ordinary execution

## Objective and contract

The candidate implements `solve(events, snapshots, side, start_price_tick, decision_time_ns,
min_sweep_levels, min_sweep_qty, min_cancel_qty) -> dict` in one fenced Python module. The complete
synthetic event and recovery contract is stated in `task.json`.

The event names, fields, sequence replay, and snapshot shape are `[OWNER]` fixture semantics. They are
not a claim about CME, Rithmic, NinjaTrader, or any other vendor's message schema. The baseline permits
inference about sweeps and liquidity behaviour only as `[HYPOTHESIS]`; this assignment tests reconstruction
of supplied evidence, not whether a sweep predicts price movement.

## Provenance

- Builds on E01 (TTW Sweeps/Native Stop Runs), E02 (DR100 stop-run proxy), E08 (MBO capture), and E09
  (TTW signal interfaces).
- The replay, book-accounting, and cancellation rules are synthetic `[OWNER]` semantics; no vendor detector is
  reused as a direct implementation.
- E02's behavioural stop-run proxy is at least three same-direction aggressor orders within three seconds,
  at least 120 lots, and at least three ticks; q06 uses a deliberately narrower full-consumption predicate.
- For q06, a sweep is valid only when all target-direction trades that consume its swept levels fall within one
  three-second (3,000,000,000 ns) event-time window from first to last contributing trade.
- E08 records no MBO order-type flag, so q06 never requires identifying a true stop order; “stop run” remains a
  proxy/reference label only. The assignment adds explicit replay recovery and mixed-evidence abstention.
- Commercial behaviour is `[VENDOR]`/`[HYPOTHESIS]` context, not mathematical ground truth.

## Boundaries

- Sequence continuity/recovery is an `[EXCHANGE]`-motivated discipline, while the JSON protocol and sweep window
  are `[OWNER]` semantics.
- `[VENDOR]`/`[HYPOTHESIS]` stop-run and sweep behaviour is reference-only; true stop-order identity is outside
  the MBO evidence and outside the graded interface.

## Provenance-tagged rules

- MDP 3.0 packet sequence numbers and the need to recover a missing sequence before trusting the book are
  `[EXCHANGE]` properties recorded in `BASELINE.md`; the exact JSON protocol here is `[OWNER]`.
- A quote is an absolute displayed quantity, a trade consumes displayed quantity, and a cancel removes
  displayed quantity `[OWNER]`.
- For target side A, buy-aggressor trades consume asks; for target side B, sell-aggressor trades consume
  bids `[OWNER]`. This is a fixture interpretation, not an assertion about an unprovided vendor field.
- A sweep is evidence of full consumption at consecutive target-side ticks beginning at the supplied start
  tick and satisfying the supplied integer thresholds `[OWNER]`; all contributing target-direction trades
  must also fit the three-second event-time window stated above.
- An explicit cancel is not execution evidence `[OWNER]`; when sweep and cancellation evidence coexist at
  the configured thresholds the classifier must abstain `[OWNER]`.
- `status` reports replay/validation outcome and `label` reports classification outcome. `status` is `abstain`
  only for `no_data`, `invalid_transition`, `conflicting_duplicate`, or `unrecovered_gap`; after a successful
  replay it is `recovered` if snapshot recovery was used, otherwise `complete`, regardless of `label`. Thus
  mixed sweep/cancellation evidence has `status=complete` or `recovered`, `label=abstain`, and
  `reason=mixed_sweep_and_cancellation`.
- The complete reason vocabulary is `no_data`, `invalid_transition`, `conflicting_duplicate`,
  `unrecovered_gap`, `mixed_sweep_and_cancellation`, `consecutive_levels_consumed`, `explicit_cancellation`,
  `single_level_execution`, and `insufficient_evidence`. For successful replay, reason precedence is mixed
  evidence, sweep, cancellation, ordinary execution, then insufficient evidence; the corresponding labels are
  `abstain`, `sweep`, `cancellation`, `ordinary_execution`, and `abstain`.
- Whether sweeps, cancellations, or ordinary execution predict continuation is not established here and is
  only a `[HYPOTHESIS]` outside this reconstruction task.

## Timing, arithmetic, and fixtures

The call horizon is `decision_time_ns`. Only `recv_time_ns <= decision_time_ns` and event
`decision_time_ns <=` the call horizon are observable `[OWNER]`; `event_time_ns` is descriptive and cannot
make a late-arriving event visible `[OWNER]`. Eligible events are deduplicated and replayed by integer
sequence. The fixtures cover out-of-order input, identical duplicate replay, an unrecovered gap, matching
snapshot recovery, an explicit repeated-local-time/DST session boundary, and a late receive-time probe.

Prices are integer ticks and quantities are integer contracts `[OWNER]`; no floating-point arithmetic is
needed. A trade or cancel exceeding displayed quantity is an invalid transition `[OWNER]`. The minimum
levels and quantity arguments are supplied task thresholds, not universal market thresholds `[OWNER]`.

## Missing specification

The baseline does not provide a vendor-specific sweep message, cancellation reason, queue model, or
snapshot wire format. The assignment therefore says exactly what its synthetic fixtures mean and does not
invent vendor behaviour. It grades only the stated evidence reconstruction and explicit abstention.
