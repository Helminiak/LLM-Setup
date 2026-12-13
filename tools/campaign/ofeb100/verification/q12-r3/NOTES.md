# q12 independent verification

Every distributional field is uniquely determined for a fixed set of observed selected episodes, including the empty set. The supplied fixtures also determine that set unambiguously wherever they complete. The full API still leaves duplicate identity and malformed-transition handling partly unspecified, so some inputs admit different decisions about whether to emit statistics.

## Distribution derivation

For each observed path, multiply each price change from entry by direction. MFE is the positive part of the maximum signed move. MAE is the positive part of the negated minimum. Calculate each distribution over its own values, with one value per observed episode.

For a nonempty sample of size `n`, the sum is the total and the floor mean is the total integer-divided by `n`. Each range is the two-element list `[min, max]`. Read the five quantiles from ascending values at one-based ranks `1`, `ceil(n/4)`, `ceil(n/2)`, `ceil(3*n/4)`, and `n`, in that order. The variance numerator is `n * sum(x*x) - sum(x)**2` and the shared denominator is `n*n`. Retain the stated denominator even when the fraction can be reduced. At zero observations both ranges are integer `0`, both quantile lists are `[]`, and sums, floor means, variance numerators and the variance denominator are all `0`.

A rotation requires a qualifying favorable move and a qualifying adverse move at a strictly later step. Count each observed episode at most once. Floor the count scaled by one million and divided by `n` to obtain the ppm rate. For a completed result with zero observations, the zero-fill rule gives count and rate `0`. The empty-sample uncertainty code is explicitly `1`. Completed results always disclose overlap.

In the positive fixture, selected sequences 1, 3, and 4 have signed paths `[2, -2, 3]`, `[1, -1, 2]`, and `[2, -2, 1]`. Sequences 1 and 4 rotate at threshold 2, giving `666666` ppm. There are three eligible episodes, three observations, two sessions, one duplicate, and zero censored paths. The uncertainty code is `0`.

| Distribution | Sum | Floor mean | Range | Quantiles | Variance numerator |
| --- | --- | --- | --- | --- | --- |
| MFE | 7 | 2 | `[2, 3]` | `[2, 2, 2, 3, 3]` | 2 |
| MAE | 5 | 1 | `[1, 2]` | `[1, 1, 2, 2, 2]` | 2 |

The shared variance denominator is 9. The uncertainty fixture has a singleton MFE of 4 and MAE of 0, so each quantile repeats its singleton value five times, each variance numerator is 0, the denominator is 1, and uncertainty is 1. Each of the missing and causality fixtures leaves visible steps 1 and 3, gives one censored path, and uses the empty distribution encoding. The conflicting fixture has two horizon-eligible records with the same sequence and different path prices, so it abstains.

## Remaining ambiguities and implementation choices

1. **Episode duplicate identity.** The text orders episode deduplication before condition selection and path filtering, and says to deduplicate identical episodes. The implementation compares entire records, including path-list order and horizon-invisible points. The statement that out-of-order input is harmless could also support comparing episodes after canonicalizing their paths by step. The causal evidence rule could support comparing only horizon-visible points. Two same-sequence copies with steps 1 and 2 in opposite list order therefore produce a conflict under whole-record equality and one observation under step-canonical equality. Copies differing only in a late point pose a similar choice between raw and horizon-visible identity. Neither case appears in the fixtures.

2. **Malformed required transitions.** The status and its precedence are listed without defining the transitions or their invalidity conditions. The implementation treats missing or mistyped required fields on inspectable records as malformed. It validates the eligible episode schema and the fields used to filter path points on selected episodes, then validates step and price for visible points. It returns a detectable conflict ahead of a malformed-record flag. A record missing data needed to classify its horizon eligibility produces `invalid_transition` when no conflict is detectable. Other readings could require monotone timestamps, treat nonpositive steps as invalid, or restrict structural validation to condition-selected episodes. The implementation applies only the stated time predicates and censors any well-typed visible step set that fails the exact `1..maximum_step` rule. It excludes an integer direction outside `{1, -1}` after counting the matching condition, following the explicit direction filter even though the input schema declares only those two values.

3. **Call-argument bounds and empty uncertainty.** The text uses integer thresholds and sample limits without stating bounds. The implementation applies the rotation inequalities literally, with the later-step requirement even at a threshold of zero or below. It gives the explicit empty-sample code `1` priority over the general `sample_count < min_samples` rule, which would give code `0` for an empty sample at a nonpositive limit.

4. **Abstention shape.** The full schema is required for completed results. The specification permits status and reason alone on abstention without enumerating any permissible extra fields. The implementation emits those two fields.

## Stated behavior without a direct fixture case

- Episode horizon exclusion, the `no_data` branch, and condition selection yielding zero episodes are specified. Condition selection yielding zero episodes completes with zero censored paths.
- The path decision-time and strict event-after-episode-decision filters are specified. The causality fixture isolates late receive time. A fully filtered path is censored, while a nonempty contiguous visible prefix is observed even if later points exist beyond the horizon.
- Visible path-point replays and conflicts are specified. Each extra identical eligible episode or visible point contributes one duplicate. An episode replay is removed before processing its path, and a visible replay on a censored selected path still counts. Horizon-eligible episode conflicts are checked even for other conditions. Path-point conflicts are checked only in selected paths after visibility filtering.
- The precedence between a conflict and a separately malformed record is stated. No fixture defines malformed transitions or combines the two errors.
- A selected censored episode still contributes its session. The implementation compares opaque IDs by exact string equality and never returns them. Extra keys lie outside the stated schema. Whole-record equality includes them.
