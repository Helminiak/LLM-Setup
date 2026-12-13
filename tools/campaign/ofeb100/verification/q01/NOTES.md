# Independent verification notes

## Interpretation and assumptions

- The active session is the unique half-open session containing `decision_time_ns`.
  A decision exactly at `close_ns` is therefore closed, while one exactly at
  `open_ns` is active.
- Eligibility is determined by the event's session and inclusive receive cutoff.
  The specification does not add an event-time filter for snapshots or increments;
  event source timestamps are consequently not used to order q01 replay.
- A snapshot is selected by maximum `through_seq` among eligible snapshots. The
  supplied guarantee that equal-watermark snapshots have identical books removes
  any tie-breaking ambiguity.
- Retransmissions are deduplicated by sequence. The inputs guarantee identical
  payloads, so retaining any eligible copy is equivalent.
- A visible gap means an observed sequence is greater than the next required
  sequence. If no greater sequence is observed, the replay remains `LIVE` through
  the last contiguous sequence, as required by the explicit unseen-tail rule.
- Queue priority is represented by the order of the internal list. A same-price
  modify with unchanged or reduced quantity updates in place; a size increase or
  price change removes and appends the order.
- Snapshot order-list order is used as the initial front-to-back priority at each
  side and price. A probe is ahead of the orders before it at its exact side and
  price, and absent probes map to null.

## Specification limits

- The specification does not state what to do with malformed or contradictory
  retransmissions, but it explicitly says those inputs are excluded.
- It does not explicitly say whether an eligible event's `event_time_ns` must lie
  inside the active session. I use the declared session field and receive cutoff,
  since those are the stated eligibility rules.
- It does not define behavior for duplicate live order IDs, unknown order IDs, or
  invalid execute quantities; the stated snapshot/replay guarantees exclude all
  such cases.
