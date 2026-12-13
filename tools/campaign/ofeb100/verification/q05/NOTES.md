# Independent verification notes

## Ambiguities and interpretations

- The specification says the certified window has `end <= decision`, but also says start, end, and decision must be in one session whose `close_ns` is exclusive. I require all three timestamps to satisfy `open_ns <= t < close_ns`. Thus an end exactly at a session close is a session boundary for Q05; this follows the stated session-membership rule because Q05 does not grant the explicit close exception used by Q09.
- “Matching eligible” snapshots and seals are interpreted as records at the exact boundary timestamp, in the chosen session, received by the decision cutoff. Repeated matching markers are assumed to agree as stated; the first matching copy is sufficient.
- A retransmitted sequence is compared after removing only `recv_time_ns`. If copies of one sequence disagree in any other field, I treat the certified sequence evidence as unusable (`sequence_gap`), since the specification only defines identical retransmissions.
- The assignment is for one resting side and price, and add/modify/cancel records in the supplied protocol have no separate side/price fields. I therefore treat every such certified mutation as belonging to the selected side and level, as the spec’s “affect only the selected side and level” describes the scope of this API.
- Corrections are resolved in increasing sequence order and only change the final quantity of their earlier in-range trade. The input contract says a correction names a valid earlier trade; behavior for a malformed target is therefore not independently specified.
- The opportunity wording could be read as allowing a queue of opportunities. I interpret it as one active opportunity: every effective mutation consumes the current one, and a depleting hit then opens the next one. This is also the only interpretation consistent with “a consuming hit may open a new opportunity of its own.”

## Assumptions

- Inputs satisfy the stated integer/type and domain constraints. Invalid display operations and trade underflow are handled by the specified `invalid_display_replay` result.
- The last eligible correction is the one with greatest sequence, because certified events are processed in sequence order.

## Not uniquely determined / missing

- The specification does not define a separate output for conflicting duplicate marker records or conflicting retransmissions. The implementation maps the latter to `sequence_gap`; marker copies are assumed consistent per the stated protocol.
- It does not specify how to handle a correction whose referenced trade is absent, or malformed increment kinds. Those cases are outside the declared input contract and are not given a deterministic abstention reason.
