# Q12 — conditional rotation statistics, MFE/MAE, uncertainty, and distributions

## Objective and contract

The candidate implements `solve(episodes, condition_value, decision_time_ns, rotation_threshold_ticks,
min_samples) -> dict` in one fenced Python module. The exact synthetic schema and output vocabulary are
in `task.json`. The assignment requires calculation, not a narrative about trading statistics.

## Provenance-tagged rules

- Prices and quantities are integer ticks/contracts `[OWNER]`; no floating-point accumulation is permitted.
- MFE, MAE, the rotation predicate, nearest-rank quantiles, ppm rate, and the variance numerator/denominator
  are `[OWNER]` definitions for this benchmark. They are not claims that rotational behaviour predicts ES
  returns `[HYPOTHESIS]`.
- Causal receive-time filtering, replay deduplication, and explicit censoring of incomplete paths are
  `[OWNER]` evidence rules. A missing point is not silently interpolated.
- The fixed conditional distribution is explicitly not a rolling or out-of-sample estimate `[OWNER]`; the
  output disclosure flag prevents a reader from mistaking overlapping paths for independent observations.
- The sample uncertainty code is a small-sample warning `[OWNER]`, not a confidence interval and not a
  market conclusion. No unlisted threshold is treated as universal.

## Timing, ordering, and sessions

Episode and path receive/decision timestamps are authoritative for this synthetic evidence stream `[OWNER]`.
Path points are sorted by their integer step after filtering; out-of-order input is therefore harmless,
while duplicate/conflicting steps are handled explicitly. The opaque session ID is counted but never emitted,
so repeated local times (a DST-like boundary) cannot be merged by string spelling.

## Missing specification

The baseline does not specify a vendor episode schema, path sampling policy, confidence interval convention,
or a definition of rotational price action. This assignment supplies all of those as `[OWNER]` synthetic
semantics and deliberately makes no predictive claim.

`eligible_count` is the number of unique horizon-eligible episodes after episode-sequence deduplication and
after applying `condition_value`, but before direction filtering, path observation, or censoring. Thus an
episode that is horizon-eligible but has another condition is not included in this denominator. `session_count`
counts distinct session IDs among selected episodes, including selected episodes later censored.

Completeness is determined solely by the causally visible fixture points: a selected path is observed exactly
when it has at least one visible point and its distinct visible steps are precisely `1, 2, ..., maximum_step`.
A contiguous prefix ending at the maximum visible step is observed because no planned length or terminal
marker is supplied. An empty visible path or any missing interior step is censored; no unprovided expected
length is inferred.

Status and reason semantics are exhaustive and ordered. No eligible episode returns `status="abstain",
reason="no_data"`. A conflicting episode or path-point duplicate returns `"abstain",
"conflicting_duplicate"`, and a malformed required transition returns `"abstain", "invalid_transition"`.
Otherwise return `status="complete", reason="no_observations"` when no selected episode is observed (with
zero-filled statistics and censored paths counted), or `status="complete", reason="complete_statistics"`
when at least one observed sample exists. A nonempty eligible set whose condition selects nothing is also a
completed no-observations result with zero censored paths. The full result schema is used for all completed
paths; abstentions may contain only status and reason.
