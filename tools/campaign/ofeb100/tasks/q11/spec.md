# Q11 Causal minute-of-day volume baseline

[OWNER] Implement `minute_baseline(case)`. Reconstruct minute volumes available at the decision and compare the target volume to the same local minute of day from the preceding 20 scheduled sessions.

## Provenance

- Builds on E03's point-in-time time-of-day baseline construction and E04's session-block coverage/statistics
  discipline.
- The causal publication, missing-versus-zero distinction, and exact integer dispersion arithmetic are reused
  directly; adaptive production baselines remain subject to the evidence limits in E03.
- E01 records a production adaptive-scaling floor of at least five sessions. Q11's `[OWNER]` benchmark permits
  `min_observations` from 2 to 20 as a deliberately different small-sample construction for fixture coverage.
- Therefore a two-observation result is not presented as an E03-compliant adaptive baseline; production reuse of
  E03 requires the five-session floor, while q11 tests the separately declared owner threshold.
- The assignment adds DST/offset-aware slot matching, replayed publication revisions, and causal target gating.
- E03/E04 are `[EMPIRICAL]` engineering references; the abnormality threshold is not a market law.

## Boundaries

- Calendar, publication, baseline, and threshold rules are `[OWNER]`; no vendor minute-publication guarantee is
  asserted.
- E03/E04 are `[EMPIRICAL]` references, and any predictive interpretation is `[HYPOTHESIS]`, not part of grading.

[OWNER] Return exactly one fenced ```python block with its closing fence on a separate line. Surrounding whitespace is allowed. The grader passes a decoded JSON object to `minute_baseline(case)`. Return plain dicts, lists, strings, integers and None, with string dict keys. Use pure Python. The grader also permits imports from `bisect`, `collections`, `dataclasses`, `enum`, `functools`, `heapq`, `itertools`, `operator` and `typing`. The module runs in an isolated subprocess. External I/O, reflective interpreter access and attribute-based string formatting are disallowed. Use integer arithmetic throughout. Float literals, float conversion and true division are disallowed. Volumes are integer contracts and may exceed the exact binary64 range. Times are UTC epoch nanoseconds. There are no price or money fields.

## Calendar and target

[OWNER] The input has integer `target_session_id`, `minute_of_day` in [0, 1439], `decision_time_ns`, and `min_observations` in [2, 20]. The known-in-advance calendar `sessions` contains distinct integer `session_id` values, including the target, with nonoverlapping UTC session bounds `[open_ns, close_ns)`. It also supplies each session's `offsets`, a list of segments with `start_ns`, `end_ns` and signed `utc_offset_min`. The nonoverlapping segments cover the session exactly and use inclusive starts and exclusive ends. All segment and session boundaries are aligned to UTC minutes. Session IDs and list order do not encode chronology.

[OWNER] One minute is 60,000,000,000 ns. An open UTC slot starts at an aligned UTC minute u and covers [u, u + one minute). Its local minute of day is (u // one minute + the applicable offset) modulo 1440. A session matches the requested minute only when exactly one of its slots has that minute of day. A skipped, repeated or closed minute gives no match, even if a repeated minute has data for just one occurrence. This uses the supplied local-clock offsets even in overnight sessions or across a clock change. For the target, require a unique match, then require slot end <= decision <= target session close. A decision at the exact close is allowed.

## Point-in-time observations

[OWNER] Each event carries integer `session_id`, `slot_start_ns`, `event_time_ns`, `recv_time_ns`, and `seq`, plus `kind` as described below. Its slot is open in its stated session. The source publication time `event_time_ns` is at or after slot end and at or before receipt time. Publications can occur after the session ends. Use only receipts at or before decision for both the target and history. Events and retransmissions may arrive out of sequence and appear in any list order. Revisions received by decision may change a past observation, including one from a closed session.

[OWNER] For any matching slot, the eligible `seal` with highest `seq` defines its published version. A `seal` has no quantity and does not consume a sequence. A `snapshot` with nonnegative integer `qty` is authoritative at its `seq` even if packets before that sequence are missing. Start with the eligible snapshot at the highest `seq` no greater than the published version. Apply every `adjust` in the subsequent sequence range through the published version once. Each `adjust` consumes a sequence and adds its signed integer `qty_delta` to the slot's volume. Sequences are nonnegative for seals and snapshots and positive for adjustments. For a slot, repeated records of the same kind and sequence agree on payload and source time and may differ in receipt time. A seal, snapshot and adjustment may share a sequence. The snapshot at that sequence already incorporates the adjustment there. Disregard unpublished revisions above the highest eligible seal. If the seal or an eligible starting snapshot is missing, or there is a gap in required adjustments, the slot is missing. A later eligible snapshot can bridge a gap. Completed paths yield nonnegative volume. A certified zero is an observation.

## Rolling statistics and abnormal observations

[OWNER] Take up to 20 sessions with opens strictly before the target session open, using the 20 most recent by open. Count early closes, skipped and repeated minutes, and missing observations against the 20-session limit. Never backfill from older sessions or another minute. Use the certified quantities from uniquely matched slots. Include historical abnormal observations and certified zeros. The target and all later sessions are excluded from this history.

[OWNER] With n historical observations, let S be the sum of quantities, Q the sum of squared quantities, and D = n × Q − S². Report the mean as [S, n] if n > 0 and null otherwise. Report the unbiased sample variance as [D, n × (n − 1)] if n >= 2 and null otherwise. Report both fractions unreduced. Counts and sample variance convey coverage and dispersion. Adjacent estimates can share observations and are dependent. The benchmark threshold has no significance or predictive interpretation and makes no out-of-sample claim.

[OWNER] Once n >= `min_observations` and the target volume x is certified, let d = n × x − S. An observation is abnormal if d is nonzero and either D is zero or (n − 1) × d² >= 9 × n × D. This is a two-sided, inclusive three-sample-standard-deviation rule. For an abnormal observation, d > 0 gives the high label and d < 0 gives the low label. Exact equality with the mean is normal, including for zero dispersion.

## Exact result

[OWNER] Return exactly `{"status": ..., "current_qty": ..., "baseline": ...}`. The complete accepted string vocabulary for `status`, in precedence order, is:

1. `NO_TARGET_SLOT` if the target minute has no unique slot.
2. `DECISION_OUTSIDE_SLOT` if the target has a unique slot but the decision is outside the permitted decision interval.
3. `MISSING_CURRENT` if the target volume is missing.
4. `INSUFFICIENT_HISTORY` if n < `min_observations`.
5. `HIGH` if the observation is abnormally high.
6. `LOW` if the observation is abnormally low.
7. `NORMAL` otherwise.

[OWNER] For `NO_TARGET_SLOT` and `DECISION_OUTSIDE_SLOT`, set `current_qty` and `baseline` to null. In all other cases, `baseline` has exactly `prior_sessions` (number of scheduled sessions in the selected window), `matched_slots` (number of those sessions with a unique matching minute), `observed` (n), `mean` and `sample_variance`. Set `current_qty` to the certified quantity, or null for `MISSING_CURRENT`. There are no other string-valued output fields.

[OWNER] The input calendar, observation revisions, missing rules and threshold are supplied benchmark conventions. No vendor minute-publication or recovery guarantees are specified. This code assignment is non-risk-critical and has an 8192-token completion budget and a 300-second grading budget.
