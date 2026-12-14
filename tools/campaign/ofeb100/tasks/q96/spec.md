# Q96 — Separating capability from prompt compliance

[HYPOTHESIS] An evaluation score is not a capability result if the correct answers were supplied by the prompt. A model that repeats an answer the prompt already stated has demonstrated prompt compliance, not capability. Capability credit must be awarded only to correct answers on uncontaminated items, while correct answers on prompt-exposed items are reported separately as compliance and are never allowed to lift the capability score or the capability verdict.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `derive(packet)`. Use integer arithmetic only: no floats, no division yielding a float, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `derive` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with exactly these five keys. Every number is a JSON integer; a JSON boolean is not an integer. Lists may be given in any order.

- `results` is a non-empty list of four-element rows `[item_id, correct, prompt_gave_answer, points]`:
  - `item_id` is an integer `>= 0` and unique across the list;
  - `correct` is `0` or `1` (1 means the answer matched the target);
  - `prompt_gave_answer` is `0` or `1` (1 means the prompt itself supplied the answer for this item);
  - `points` is an integer `>= 1`, the item's weight. Points are a `[OWNER]` fixture weight unit, not exchange currency.
- `min_items` is an integer `>= 1`, the minimum total number of result rows.
- `min_uncontaminated` is an integer `>= 1`, the minimum number of rows with `prompt_gave_answer == 0`.
- `threshold_num` and `threshold_den` are integers with `threshold_den >= 1`, `threshold_num >= 0`, and `threshold_num <= threshold_den`; together they state the capability threshold `threshold_num / threshold_den`.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "item_count": int, "effective_count": int, "total_points": int, "capability_points": int, "compliance_points": int, "prompt_exposed_points": int, "margin_num": int, "capability_num": int, "capability_den": int, "compliance_num": int, "compliance_den": int}`. No other keys, no strings in integer fields.

1. **Invalid inputs.** If any of the following holds, return status `"invalid"` with every integer field `0`. Every non-conforming input must return this dict and must not raise. Conditions, each independently sufficient:
   - `packet` is not a dict;
   - any required key `results`, `min_items`, `min_uncontaminated`, `threshold_num`, `threshold_den` is missing, or an unknown extra key is present;
   - `results` is not a list or is empty;
   - a result row is not a list of exactly four elements;
   - `item_id` is not an integer, is a boolean, is negative, or repeats an earlier `item_id`;
   - `correct` is not an integer (including a boolean) or is not `0` or `1`;
   - `prompt_gave_answer` is not an integer (including a boolean) or is not `0` or `1`;
   - `points` is not an integer (including a boolean), is zero, or is negative;
   - `min_items` or `min_uncontaminated` is not an integer (including a boolean) or is `< 1`;
   - `threshold_num` is not an integer (including a boolean), is negative, or exceeds `threshold_den`;
   - `threshold_den` is not an integer (including a boolean) or is `< 1`.
2. **Per-item accounting.** For a valid packet over all rows:
   - `item_count` is the number of rows; `effective_count` is the number of rows with `prompt_gave_answer == 0`;
   - `total_points` is the sum of `points`;
   - `prompt_exposed_points` is the sum of `points` over rows with `prompt_gave_answer == 1`;
   - `capability_points` is the sum of `points` over rows with `correct == 1` **and** `prompt_gave_answer == 0`;
   - `compliance_points` is the sum of `points` over rows with `correct == 1` **and** `prompt_gave_answer == 1`.
   An item that is correct with `prompt_gave_answer == 1` is prompt compliance: it contributes only to `compliance_points` and `prompt_exposed_points`, never to `capability_points`. An item that is wrong contributes to neither numerator, regardless of `prompt_gave_answer`.
3. **Sample floors.** If `item_count < min_items` or `effective_count < min_uncontaminated`, return status `"insufficient"` with every integer field `0`. Equality is admissible: exactly `min_items` rows and exactly `min_uncontaminated` uncontaminated rows are not insufficient. This check precedes threshold classification.
4. **Exact ratios and margin.**
   - `capability_num`/`capability_den` encodes `capability_points / total_points` reduced to lowest terms with denominator `> 0`; a zero numerator is encoded `0/1`.
   - `compliance_num`/`compliance_den` encodes `compliance_points / prompt_exposed_points` reduced to lowest terms with denominator `> 0`; a zero numerator with a positive prompt-exposed denominator is encoded `0/1`. When `prompt_exposed_points == 0` the empty observation set is encoded `0/0` (both `compliance_num` and `compliance_den` are `0`), not `0/1` and not an error.
   - `margin_num = capability_points * threshold_den - threshold_num * total_points`. Comparisons and differences are exact integer arithmetic; no float conversion, no rounding. Reduction is by the greatest common divisor of `abs(numerator)` and the denominator.
5. **Capability classification.** Status is determined by capability points and `margin_num`, never by raw correctness or by compliance points:
   - if `capability_points == 0` and `compliance_points > 0` → status `"prompt_compliance_only"`. This is **not** a capability result: all correct points came from items where the prompt supplied the answer; it takes precedence over the threshold comparison even if a wrong threshold arithmetic would look favourable;
   - otherwise `margin_num > 0` → `"capability_above_threshold"`;
   - otherwise `margin_num == 0` → `"capability_at_threshold"`;
   - otherwise `margin_num < 0` → `"capability_below_threshold"`.

[OWNER] `status` takes only `"invalid"`, `"insufficient"`, `"prompt_compliance_only"`, `"capability_above_threshold"`, `"capability_at_threshold"`, `"capability_below_threshold"`. Every early return (`"invalid"`, `"insufficient"`) sets all eleven integer fields to `0`. The result must be independent of the order of `results` and identical when the same packet is replayed in a fresh call. A prompt-leaked correct answer is never a capability result, however high the raw accuracy appears.

## Provenance

[OWNER] No evidence-register Q-row exists for Q96: the register's assignment table (EVIDENCE-REGISTER.md section 2) has rows for Q01–Q20 only. No row is invented for Q96; reuse and gap are stated inline here. Reused as methodology only from E04 (`aggregate.py`, the predeclared F4 screen): predeclared sample floors and explicit criteria fixed before interpretation — reused here as the per-packet `min_items` and `min_uncontaminated` floors and the explicit `threshold_num`/`threshold_den` threshold, with no imputation of missing items. E07/E08 establish that evaluation can be replayed from recorded items, but no capture field, wire format or score is asserted here. E01/E05 Flow.42 and theory-of-operation material are context only, never an oracle: no commercial detector is claimed to compute this separation, and no equivalence or superiority claim is made. E03 (`label_outcomes.py`) is **not** cited for any arithmetic here: it works in float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and has no integer-cent accounting and no calendar-spread handling. Integer-cent discipline, the 5000-cent point value and the 1250/250 outright/spread ES tick split are `[OWNER]`/`[EXCHANGE]` campaign rules, never an E03 capability, and this task uses an `[OWNER]` integer points unit rather than exchange tick arithmetic.

[OWNER] Added here and owned by this task: the synthetic evaluation packet, the prompt-exposure flag on each item, the binding rule that prompt-exposed correct answers are compliance and never capability, the separate compliance fraction with its explicit empty-set `0/0` encoding, the exact unreduced-input margin with sign and zero-crossing statuses, the precedence invalid > insufficient > prompt_compliance_only > threshold position, and the closed status vocabulary. The exercise does not train or measure a model; it grades faithful application of the stated scoring separation.

## Boundaries

[OWNER] All packets, item ids, correctness flags, prompt-exposure flags, points, floors and thresholds are synthetic. No real account, order, licensed market data, absorption marker corpus, discovery or holdout records (the 55/74 split) are used. This model-evaluation exercise controls no orders or capital.
[EXCHANGE] No exchange protocol, contract economics or tick arithmetic is asserted; `points` is an `[OWNER]` fixture weight unit. The ES point value of 5000 cents and the 1250/250 outright/spread tick split recorded in BASELINE.md are `[OWNER]`/`[EXCHANGE]` campaign rules referenced only for accounting discipline, never attributed to E03, and are not exercised here.
[VENDOR] No Flow42, TTW, Bookmap or Rithmic behaviour is asserted, approximated or compared; no vendor artifact is an oracle.
[EMPIRICAL] No measured accuracy, compliance rate, sample floor or threshold is supplied; every value is a per-packet input, not a calibrated constant.
[HYPOTHESIS] That prompt-supplied answers inflate raw accuracy without demonstrating capability, that compliance must be reported separately rather than blended into capability, and that the stated floors and threshold are meaningful are unvalidated premises of this synthetic exercise; the task grades faithful application of these stated rules, not any claim about a real model's capability.
