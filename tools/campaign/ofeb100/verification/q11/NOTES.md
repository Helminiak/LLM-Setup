# Independent verification notes

## Ambiguities and interpretations

- A UTC slot is enumerated only when its full one-minute interval lies inside `[open_ns, close_ns)`. Session and offset boundaries are stated to be minute-aligned, so this is equivalent to iterating aligned starts from open through the minute before close.
- A minute is considered matched only when exactly one slot has the requested local minute. Zero matches and repeated local minutes both produce no match, even if one repeated occurrence has a certified observation.
- The target decision interval is interpreted exactly as `slot_end <= decision_time_ns <= target.close_ns`, including equality at session close.
- For a slot, the highest eligible seal sequence is the published version. The highest eligible snapshot at or below that version is used as the replay start; every subsequent integer sequence through the published version must have an adjustment. An adjustment at the selected snapshot sequence is not reapplied because the specification says that snapshot already incorporates it.
- Duplicate records of one kind and sequence are assumed to agree except for receipt time. Conflicting copies are treated as a missing observation, since the specification does not provide a separate conflict status.
- The historical window is selected by descending `open_ns`, taking at most 20 sessions strictly before the target open. `prior_sessions` counts all selected scheduled sessions, while `matched_slots` counts only those with a unique requested-minute slot.

## Assumptions

- Sessions and offset segments satisfy the stated coverage, alignment, and non-overlap guarantees. The implementation uses the supplied offsets directly, including across overnight sessions and clock changes.
- Revisions received by the decision are considered together before replay, and certified zero quantities remain observations.

## Not uniquely determined / missing

- The specification does not state a separate result for invalid calendar segments, malformed event kinds, or conflicting same-kind records. These are outside the declared input contract; conflicting slot records are conservatively treated as missing.
- It does not explicitly define whether a partial final UTC minute could be a slot, but the boundary-alignment guarantee makes that case unreachable under the stated calendar model.
