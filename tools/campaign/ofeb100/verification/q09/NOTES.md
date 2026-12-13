# Independent verification notes

## Ambiguities and interpretations

- The Q09 text explicitly permits `end_ns == close_ns`; I therefore test session fit as `open_ns <= start_ns` and `end_ns <= close_ns`, while retaining the stated exclusive session end for source records.
- A matching anchor/seal is interpreted as an exact boundary-time marker in the chosen session received by the decision cutoff. Repeated copies are assumed to agree; the first matching copy is sufficient.
- A sequence retransmission is compared after removing only `recv_time_ns`. A conflicting copy makes the certified range unusable (`SEQUENCE_GAP`), since only identical retransmissions are defined.
- The certified range is treated as requiring one effective increment for every integer sequence from anchor+1 through seal, with source time in `[start, end)`. Corrections are increments and therefore also participate in this gap check.
- For replay, the highest eligible snapshot at or below the published seal version is authoritative. Every later sequence through the seal must then have an adjustment; an adjustment sharing the selected snapshot’s sequence is already incorporated by that snapshot and is not applied again. This is the direct reading of “the snapshot at that sequence already incorporates the adjustment there.”
- Value-area expansion is constrained to the inclusive positive-volume span `[lo, hi]`; zero-volume gap ticks inside that span may be selected and counted in the contiguous area.

## Assumptions

- Corrections are applied in increasing sequence order, so the last correction by sequence wins and can reinstate a previously busted trade.
- Corrections targeting a trade outside the certified range are ignored as explicitly required. A correction targeting a supposedly in-range trade that is absent is treated as having no effect, consistent with the declared valid stream contract.

## Not uniquely determined / missing

- The specification gives no separate status for conflicting markers, malformed increment kinds, or invalid correction targets. The implementation only assigns `SEQUENCE_GAP` to conflicting sequence evidence; other malformed cases are outside the supplied protocol contract.
