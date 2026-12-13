# Independent verification notes

## Ambiguities and interpretations

- Session membership is interpreted literally with inclusive `open_ns` and exclusive `close_ns` for all four timestamps. Therefore an end exactly at close is a `session_boundary` in Q07, which is consistent with the absence of Q09’s explicit end-at-close exception.
- Same-time auction updates are applied in sequence order and the final state at that source timestamp is used. Updates stamped exactly at `start` establish the prior bucket’s opening regime after those updates; updates exactly at `split` establish the current regime and are allowed. A change strictly after a bucket opening, including at `end`, invalidates the comparison only when the final state at that timestamp differs from the state immediately before that timestamp.
- “Repeated updates with the same final state ... do not constitute a change” is interpreted at the timestamp-group level: intermediate states within one timestamp do not independently make the bucket unstable.
- Matching marks at a boundary are selected by highest sequence. Retransmissions of a mark sequence are assumed identical as specified.
- The source-time bucket convention is applied literally: prior trades use `[start, split)` and current trades use `[split, end]`; a trade at split is current and a trade at end is current.

## Assumptions

- Corrections are processed by increasing sequence, so the last eligible correction naturally replaces the original total quantity. The correction contract is assumed to reference an earlier in-range trade.
- Unknown aggressor quantity contributes to volume and widens the feasible delta interval exactly as specified; no attempt is made to choose a direction for it.

## Not uniquely determined / missing

- The specification does not give a separate result for conflicting retransmissions or inconsistent repeated markers. The implementation treats conflicting sequence payloads as `sequence_gap` and otherwise relies on the stated agreement guarantee.
- Behavior for malformed auction regimes, corrections naming absent trades, or duplicate trade IDs is outside the declared feed contract and has no specified result.
