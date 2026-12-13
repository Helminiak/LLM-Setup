# Independent verification notes

## Interpretation and assumptions

- Session containment uses the supplied half-open UTC intervals for all three
  timestamps. Thus an endpoint equal to `close_ns` is outside the session.
- Anchors and seals are eligible when their exact marker timestamp matches the
  requested window boundary and their receive time is at or before the decision.
  Repeated matching markers are guaranteed to agree, so the first is sufficient.
- For each required sequence, I use an eligible retransmission whose source time is
  within the inclusive window. A retransmission outside the source window is not
  evidence for that certified sequence. Because retransmissions are guaranteed to
  have identical payloads, the first qualifying copy is sufficient.
- Required sequence numbers are checked only from anchor watermark + 1 through
  seal watermark. Records outside that certified range are ignored, including
  later corrections and increments.
- Corrections are resolved globally before replay: the last eligible correction
  for a trade in sequence order replaces that trade's original quantity. A zero
  replacement removes the trade, including its potential unknown-aggressor or
  depth effect.
- A quote is a response quote when its sequence is strictly greater than the
  first positive target-direction trade's sequence. This implements the explicit
  sequence-order rule even when source timestamps tie or arrive out of order.
- Adds before the first hit increase displayed depth but do not count as
  replenishment. Each later add increases displayed depth fully and matches only
  the currently outstanding aggressive balance.

## Specification limits

- The specification guarantees agreeing duplicate markers, identical
  retransmission payloads, valid correction references, and valid increment
  shapes. It does not define behavior for violations of those guarantees.
- It does not need a separate policy for an unknown-direction trade at another
  price: only a positive corrected trade at the target price is ambiguous, as
  stated.
- The phrase “eligible start anchor” does not specify a tie-break among repeated
  markers, but the agreement guarantee makes all choices equivalent.
- The source contract does not establish real-world trade attribution or hidden
  liquidity; the implementation reports only the specified synthetic predicate.
