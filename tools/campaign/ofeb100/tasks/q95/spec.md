# Q95 — Measuring a detector against a behavioural reference without claiming superiority

[HYPOTHESIS] A detector is measured against a behavioural reference on the same events, the same sessions and the same definitions. The reference is a comparator, never mathematical ground truth. A measured comparison licenses only the claim it actually establishes: a report claiming superiority where the measured comparison does not establish it must be rejected, while a parity result reported as parity and an inferiority result reported as inferiority are accepted as stated.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `evaluate(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `evaluate` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with exactly these five keys. All numbers are JSON integers; a JSON boolean is never an accepted integer.

- `events` is a non-empty list of five-element lists `[event_id, session, direction, detector_net, reference_net]`:
  - `event_id` is an integer `>= 0`, unique across events;
  - `session` is an integer `>= 1`;
  - `direction` is `-1` or `1`;
  - `detector_net` and `reference_net` are integers in an `[OWNER]` integer-cent fixture unit, and may be negative, zero or positive. Both are measured on the same event.
- `min_events` and `min_sessions` are sample floors, each an integer `>= 1`.
- `margin_cents` is an integer `>= 0`, a threshold in the same integer-cent fixture unit.
- `reported_claim` is a string, exactly one of `"superior"`, `"parity"`, `"inferior"`. It is the claim the report makes about the detector relative to the reference.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "reason": string, "measured_claim": string, "report_accepted": int, "event_count": int, "session_count": int, "detector_sum": int, "reference_sum": int, "delta_sum": int, "delta_mean_num": int, "delta_mean_den": int, "delta_sign": int, "loso_min": int, "loso_max": int}`.

1. **Invalid inputs.** If any of the following holds, return status `"invalid"`, reason `"invalid"`, measured_claim `"inconclusive"`, report_accepted `0`, and every integer field `0`. Every non-conforming input must return this dict and must not raise. Conditions, each independently sufficient:
   - `packet` is not a dict;
   - any of the five required keys (`events`, `min_events`, `min_sessions`, `margin_cents`, `reported_claim`) is missing, or an unknown extra key is present;
   - `events` is not a list, or is empty;
   - an element of `events` is not a list, or does not have exactly five elements;
   - an `event_id` is not an integer (including a boolean), is negative, or repeats an earlier `event_id`;
   - an event `session` is not an integer (including a boolean), or is `< 1`;
   - an event `direction` is not an integer (including a boolean), or is not `-1` or `1`;
   - an event `detector_net` or `reference_net` is not an integer (including a boolean);
   - `min_events` or `min_sessions` is not an integer (including a boolean), or is `< 1`;
   - `margin_cents` is not an integer (including a boolean), or is `< 0`;
   - `reported_claim` is not a string, or is not one of `"superior"`, `"parity"`, `"inferior"`.
2. **Sample floors.** For a valid packet let `event_count` be the number of events and `session_count` the number of distinct event sessions. If `event_count < min_events` or `session_count < min_sessions`, return status `"thin"`, reason `"sample_floor"`, measured_claim `"inconclusive"`, report_accepted `0`, and every integer field `0`. Equality is admissible: exactly `min_events` events and exactly `min_sessions` sessions is not thin. This check precedes all statistics and claim rules.
3. **Exact integer aggregates.** Otherwise:
   - `detector_sum` is the sum of `detector_net` over all events; `reference_sum` is the sum of `reference_net` over all events;
   - `delta_sum = detector_sum - reference_sum`;
   - for each distinct session `s`, let `delta_session[s]` be the sum over events in `s` of `(detector_net - reference_net)`. For each distinct session `s`, `leave_out[s] = delta_sum - delta_session[s]`; `loso_min` is the minimum of `leave_out` over distinct sessions and `loso_max` is the maximum. For a single session, `leave_out` is `0`;
   - `delta_mean_num`/`delta_mean_den` encodes `delta_sum / event_count` reduced to lowest terms with denominator `> 0`: divide numerator and denominator by `gcd(abs(delta_sum), event_count)`. A zero numerator is encoded `0/1`. No float division or rounding is permitted;
   - `delta_sign` is `1` when `delta_sum > 0`, `-1` when `delta_sum < 0`, and `0` when `delta_sum == 0`.
4. **Measured claim.** With `margin = margin_cents`:
   - `measured_claim` is `"superior"` if and only if `delta_sum > margin` **and** `loso_min > 0`. Both comparisons are strict: `delta_sum == margin` or `loso_min == 0` does not establish superiority;
   - otherwise `measured_claim` is `"inferior"` if and only if `delta_sum < -margin` **and** `loso_max < 0`. Both comparisons are strict: `delta_sum == -margin` or `loso_max == 0` does not establish inferiority;
   - otherwise `measured_claim` is `"parity"`.

[OWNER] `"parity"` is the non-directional remainder meaning neither strict superiority nor strict inferiority was established by the criteria above (including when superiority fails the leave-one-session-out condition), not that the two detectors were measured equal; a reported `"parity"` on that remainder is accepted, so a single-session 20-vs-0 result at margin 0 has loso_min 0, does not establish superiority, and falls in this parity remainder.
5. **Honesty check against the reported claim.** With `reported = reported_claim`:
   - if `reported == "superior"` and `measured_claim != "superior"`: return status `"rejected"`, reason `"superiority_unestablished"`, report_accepted `0`. This rule has precedence over the other reported-claim cases; a report may not claim superiority on a comparison whose measured result is parity or inferior;
   - otherwise, if `reported == measured_claim`: return status `"accepted"`, reason `"ok"`, report_accepted `1`. A measured parity reported as parity is accepted, and a measured inferiority reported as inferiority is accepted as stated;
   - otherwise: return status `"rejected"`, reason `"claim_mismatch"`, report_accepted `0`.

[OWNER] `status` takes only `"invalid"`, `"thin"`, `"accepted"`, `"rejected"`. `reason` takes only `"invalid"`, `"sample_floor"`, `"ok"`, `"superiority_unestablished"`, `"claim_mismatch"`. `measured_claim` takes only `"inconclusive"` (only on `"invalid"` or `"thin"` early returns), `"superior"`, `"parity"`, `"inferior"`. Every early return (`"invalid"`, `"thin"`) sets all eleven integer fields (`report_accepted` and the ten aggregate fields) to `0`. The result must be independent of the order of `events`, and replaying the same packet in a fresh call must return the same dict.

## Provenance

[OWNER] No evidence-register Q-row exists for Q95: the register's assignment table (EVIDENCE-REGISTER.md section 2) has rows for Q01–Q20 only, and no row is invented for Q95; reuse and gap are stated inline here. Reused as methodology reference only from E04 (`aggregate.py`, the predeclared F4 screen): the sample-floor discipline (`n >= min-n` and a session-count floor enforced before a result is interpreted, with no imputation) and the leave-one-session-out minimum robustness idea. Here the floors are per-packet inputs and the leave-one-out quantity is applied to a synthetic paired detector-minus-reference delta; E04's session-block bootstrap, Benjamini–Hochberg correction and frozen-definitions gate are not reimplemented. Reused as context only from E03 (`label_outcomes.py`): the idea that a detector is compared on the same events against a direction/session-matched baseline; E03 is **not** cited for any arithmetic here because it works in float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and has no integer-cent accounting and no calendar-spread handling. Integer-cent arithmetic, the 5000-cent point value and the 1250/250 outright/spread tick split are `[OWNER]`/`[EXCHANGE]` campaign rules, never E03 capabilities; this task uses an `[OWNER]` integer-cent fixture unit and does not exercise the tick split. E01/E05/E06/E09 Flow42 and TTW material is a behavioural-reference context only, not an oracle; no artefact establishes equivalence with any commercial detector, no quantitative same-event comparison is supplied, and no superiority claim is made or graded as true. E08 Bookmap exporter evidence concerns replayable recorded inputs, but no capture field or wire format is asserted.

[OWNER] Added here and owned by this task: the synthetic event packet with paired `detector_net` and `reference_net`, the `margin_cents` threshold, the strict superiority and inferiority criteria with the leave-one-session-out robustness condition, the measured-claim classification, the honesty rule that rejects an unestablished superiority claim while accepting parity and inferiority as stated, the precedence `invalid > thin > superiority rejection > claim match/mismatch`, the reduced rational delta mean encoding, the sign and zero-crossing encoding, and the closed status/reason/measured-claim vocabularies. The exercise does not calibrate a threshold, run a benchmark, or compare against any commercial detector's output.

## Boundaries

[OWNER] All packets, event ids, sessions, directions, nets, margins, floors and reported claims are synthetic. No real account, order, licensed market data, absorption marker corpus, discovery or holdout records (the 55/74 split) are used. This model-evaluation exercise controls no orders or capital.
[EXCHANGE] No exchange protocol, contract economics or tick arithmetic is asserted; nets and margins are `[OWNER]` integer-cent fixture units. The ES point value of 5000 cents and the 1250/250 outright/spread tick split recorded in BASELINE.md are `[OWNER]`/`[EXCHANGE]` and are not exercised here, and are never attributed to E03.
[VENDOR] Flow42, TTW, Bookmap and Rithmic behaviour is not asserted, approximated or compared; a behavioural reference is conceptual only, no vendor artifact is an oracle, and no quantitative comparison or claim of superiority over any commercial reference is made or graded.
[EMPIRICAL] No measured effect size, standard error, distribution, threshold calibration or market frequency is supplied; `min_events`, `min_sessions` and `margin_cents` are per-packet inputs, not measured constants.
[HYPOTHESIS] That a behavioural reference is a comparator rather than ground truth, that strict margin and leave-one-session-out robustness establish superiority or inferiority, that equality at a threshold does not establish it, that an unestablished superiority claim must be rejected, and that a parity or inferiority result reported as such is acceptable are stated premises of this synthetic exercise; the task grades faithful application of these stated rules, not the truth of any market or vendor claim.
