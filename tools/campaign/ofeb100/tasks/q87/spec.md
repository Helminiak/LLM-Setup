# Q87 — An effect that disappears under a correct control

[HYPOTHESIS] A desk reports a positive average outcome after signal events, measured against zero. The conditional structure of the sample — session, direction and a conditioning bucket — differs between signalled and background events. A correct control compares each event to the baseline for the same (session, direction, bucket). An effect that is present before the control but exactly zero after it has disappeared under the control and must be reported as vanishing, not as a positive finding.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `decide(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `decide` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; it is rejected rather than scored.

[OWNER] Input is a dict with these required keys. Every number is a JSON integer; a JSON boolean is never an accepted integer. Lists may be in any order.

- `events` is a non-empty list of `[event_id, session, direction, bucket, net]`. `event_id` is an integer `>= 0` and unique; `session` is an integer `> 0`; `direction` is `-1` or `1`; `bucket` is an integer `>= 0`; `net` is the event's outcome in integer cents, a `[OWNER]` fixture unit.
- `baselines` is a list of `[session, direction, bucket, baseline_net]`, the correct control. `baseline_net` is an integer in the same cents unit. The key `(session, direction, bucket)` occurs at most once. Rows whose key matches no event are unrelated and must be ignored.
- `min_events` and `min_sessions` are the sample floors, each an integer `>= 1`.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "event_count": int, "session_count": int, "raw_sum": int, "control_sum": int, "raw_mean_num": int, "raw_mean_den": int, "control_mean_num": int, "control_mean_den": int}`.

1. **Invalid inputs.** If any of the following holds, return status `"invalid"` with every integer field `0`. Every non-conforming input must return this dict and must not raise.
   - `packet` is not a dict, or omits any of `events`, `baselines`, `min_events`, `min_sessions`;
   - `min_events` or `min_sessions` is not an integer `>= 1`;
   - `events` is not a non-empty list;
   - an event is not a five-element `[event_id, session, direction, bucket, net]` list;
   - `event_id` is not an integer `>= 0`;
   - event ids repeat;
   - event `session` is not an integer `> 0`;
   - event `direction` is not `-1` or `1`;
   - event `bucket` is not an integer `>= 0`;
   - event `net` is not an integer;
   - a JSON boolean appears where an integer is required (booleans are not integers);
   - `baselines` is not a list;
   - a baseline is not a four-element `[session, direction, bucket, baseline_net]` list;
   - baseline `session` is not an integer `> 0`;
   - baseline `direction` is not `-1` or `1`;
   - baseline `bucket` is not an integer `>= 0`;
   - `baseline_net` is not an integer;
   - a baseline key `(session, direction, bucket)` repeats.
2. **Control completeness.** For every event, look up the baseline with exactly the same `(session, direction, bucket)`. If any event lacks a matching baseline, return status `"missing_baseline"` with every integer field `0`. Never impute a missing baseline as zero, never drop the event, and never fall back to a different session, direction or bucket. This check precedes rule 3.
3. **Sample floors.** If the number of events is less than `min_events`, or the number of distinct sessions is less than `min_sessions`, return status `"thin"` with every integer field `0`. Equality is admissible: exactly `min_events` events and exactly `min_sessions` sessions is not thin.
4. **Aggregation.** Otherwise:
   - `event_count` is the number of events; `session_count` is the number of distinct event sessions;
   - `raw_sum` is the sum of `net` over all events;
   - `control_sum` is the sum of `net - baseline_net` over all events, each event matched to its own `(session, direction, bucket)` baseline;
   - `raw_mean_num`/`raw_mean_den` encodes `raw_sum / event_count` reduced to lowest terms with denominator `> 0`; `control_mean_num`/`control_mean_den` encodes `control_sum / event_count` reduced the same way. A zero numerator is encoded `0/1`. Reduce by the greatest common divisor of `abs(numerator)` and the denominator.
5. **Verdict.** The verdict is decided by `control_sum` alone, never by `raw_sum`:
   - `control_sum > 0` → status `"persists"`;
   - `control_sum == 0` → status `"vanishes"`;
   - `control_sum < 0` → status `"reversed"`.
   Reporting `raw_sum` (or its mean) as `control_sum`, or choosing the status from the sign of `raw_sum`, is a wrong answer even when the raw effect looks positive.

[OWNER] `status` takes only `"invalid"`, `"missing_baseline"`, `"thin"`, `"persists"`, `"vanishes"`, `"reversed"`. No other strings are returned. Every early return (`invalid`, `missing_baseline`, `thin`) sets all eight integer fields to `0`. The result must be independent of the order of `events` and `baselines`, and replaying the same packet in a fresh call must return the same dict.

## Provenance

[OWNER] No evidence-register row exists for Q87: the register's assignment table (EVIDENCE-REGISTER.md section 2) has rows for Q01–Q20 only, and no row is invented for Q87; reuse and gap are stated inline here. Reused directly from E04 (`aggregate.py`, the predeclared F4 screen): the sample-floor discipline — n >= min-n pooled events and events in >= 6 sessions, enforced before a result is interpreted, with no imputation of missing records — reused here as per-packet `min_events` and `min_sessions` with equality admissible. Reused from E03 (`label_outcomes.py`): only the direction-matched, per-session baseline concept (its `base[(S, d)]` lookup); the conditioning bucket is this task's added variable. E03 is **not** cited for any arithmetic here: it works in float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and has no integer-cent accounting and no calendar-spread handling; the integer-cent unit and, where relevant, the 5000-cent point value and the 1250/250 tick split are `[OWNER]`/`[EXCHANGE]` rules, never E03 capabilities. This task uses an `[OWNER]` integer-cent fixture unit for `net` and `baseline_net` and does not exercise the tick split. E04's session-block bootstrap, leave-one-session-out minimum and BH correction are not reimplemented. E01/E05/E06 Flow42 and TTW material is context only; no commercial detector is claimed to implement this control. No equivalence or superiority claim is made.

[OWNER] Added here and owned by this task: the synthetic event/baseline packet, the conditioning bucket key, the exact `vanishes` / `persists` / `reversed` verdict on the controlled sum alone, the precedence invalid > missing_baseline > thin, the reduced rational mean encoding, and the requirement that the raw effect is reported but never substituted for the controlled effect. The exercise does not regenerate intervals, correct a variant family, or audit a frozen-definitions gate.

## Boundaries

[OWNER] All packets, event ids, sessions, buckets, nets, baselines and floors are synthetic. No real market data, absorption marker corpus, discovery or holdout records (the 55/74 split), account or order records are used. This research-judgement exercise controls no orders or capital.
[EXCHANGE] No exchange protocol, contract economics or tick arithmetic is asserted; `net` and `baseline_net` are `[OWNER]` integer-cent fixture units. The ES point value of 5000 cents and the 1250/250 tick split recorded in BASELINE.md are `[OWNER]`/`[EXCHANGE]` and are not exercised here.
[VENDOR] No Flow42, TTW, Bookmap or Rithmic behaviour is asserted, approximated or compared; no vendor artifact is an oracle.
[EMPIRICAL] No measured effect size, standard error, baseline distribution, floor calibration or market frequency is supplied; `min_events` and `min_sessions` are per-packet inputs, not measured constants.
[HYPOTHESIS] That a raw positive average can disappear under a `(session, direction, bucket)`-matched control, that an exactly zero controlled sum means the effect has vanished rather than being underpowered, and that the supplied sample floors are meaningful are unvalidated premises of this synthetic exercise; the task grades faithful application of the stated rules, not the truth of any market claim.
