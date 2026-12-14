# Q92 — Provenance of a derived statistic

[HYPOTHESIS] A derived statistic is only auditable if its result carries the exact set of inputs it depends on. A declaration that omits a used input is incomplete and must be rejected; a declared dependency that the derivation did not use is a provenance defect and must be detectable. Provenance is a property of the derivation as executed, not of what the author believed the formula used.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `derive(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `derive` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with the following keys. All numbers are integers; booleans are not integers.

- `inputs` is a dict with exactly these five keys:
  - `prices_cents`: a non-empty list of integers `>= 0`, each an observed price in integer cents;
  - `volumes`: a non-empty list of positive integers with the same length as `prices_cents`; entry `i` is the volume paired with `prices_cents[i]`;
  - `reference_cents`: an integer benchmark price in cents, which may be negative, zero or positive;
  - `fee_cents`: a non-negative integer fee per volume unit in cents;
  - `adjustment_cents`: an integer per-volume-unit adjustment in cents, which may be negative, zero or positive.
- `include_fee` is exactly `0` or `1`. It controls whether `fee_cents` is used by the formula and whether `fee_cents` is a dependency.
- `include_adjustment` is exactly `0` or `1`. It controls whether `adjustment_cents` is used by the formula and whether `adjustment_cents` is a dependency.
- `declared_dependencies` is a list of distinct strings drawn from the five `inputs` key names: `"prices_cents"`, `"volumes"`, `"reference_cents"`, `"fee_cents"`, `"adjustment_cents"`.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "reason": string, "used_dependencies": [string], "missing_dependencies": [string], "unused_dependencies": [string], "stat_num": int, "stat_den": int, "stat_sign": int}`. Every returned string list is sorted ascending; an empty list is `[]`.

1. **Invalid inputs.** If any of the following holds, return status `"invalid"`, reason `"invalid"`, all three string lists `[]`, and every integer field `0`. Every non-conforming input must return this dict and must not raise. Conditions, each independently sufficient:
   - `packet` is not a dict;
   - `inputs` is missing, or is not a dict;
   - `inputs` does not have exactly the five required keys: a required key is missing (`prices_cents`, `volumes`, `reference_cents`, `fee_cents`, or `adjustment_cents`), or an unknown extra key is present;
   - `prices_cents` is not a list, is empty, contains a non-integer (including a boolean), or contains a negative integer;
   - `volumes` is not a list, is empty, has a length different from `prices_cents`, contains a non-integer (including a boolean), or contains a non-positive integer (zero or negative);
   - `reference_cents`, `fee_cents` or `adjustment_cents` is not an integer (including a boolean);
   - `fee_cents` is negative;
   - `include_fee` is missing, is not an integer (including a boolean), or is not `0` or `1`;
   - `include_adjustment` is missing, is not an integer (including a boolean), or is not `0` or `1`;
   - `declared_dependencies` is missing, is not a list, contains an element that is not a string, contains a name outside the five-key vocabulary, or contains a repeated name.
2. **Exact derived statistic.** For a valid packet let `prices_cents[i]` and `volumes[i]` be paired by index, with `total_volume = sum(volumes)` and `weighted_sum = sum(prices_cents[i] * volumes[i])`. Then
   `stat_num = weighted_sum - reference_cents * total_volume`,
   adding `adjustment_cents * total_volume` when `include_adjustment == 1` and subtracting `fee_cents * total_volume` when `include_fee == 1`.
   `stat_den = total_volume`, reported raw and never reduced by a gcd. Both are exact integers; no float division or rounding is permitted. `stat_sign` is `1` when `stat_num > 0`, `-1` when `stat_num < 0`, and `0` when `stat_num == 0`.
3. **Dependency set as executed.** The used dependencies are exactly the names whose values the derivation actually reads:
   - `"prices_cents"`, `"volumes"` and `"reference_cents"` are always used;
   - `"adjustment_cents"` is used if and only if `include_adjustment == 1` (regardless of whether `adjustment_cents` is zero);
   - `"fee_cents"` is used if and only if `include_fee == 1` (regardless of whether `fee_cents` is zero).
   Let `used` be that set and `claimed` the set of names in `declared_dependencies`.
   - `missing_dependencies` is the ascending list of names in `used` and not in `claimed`;
   - `unused_dependencies` is the ascending list of names in `claimed` and not in `used`;
   - `used_dependencies` is the ascending list of names in `used`.
4. **Provenance classification.** With the lists above computed, apply this precedence:
   - `missing_dependencies` is non-empty → status `"incomplete"`, reason `"missing_dependency"`;
   - otherwise `unused_dependencies` is non-empty → status `"unused_declaration"`, reason `"unused_dependency"`;
   - otherwise → status `"ok"`, reason `"ok"`.
   When both a missing and an unused dependency exist, status is `"incomplete"` (missing wins) and both lists still report their contents. Rules 2 and 3 are still computed and reported for valid packets whose provenance status is `"incomplete"` or `"unused_declaration"`.

[OWNER] `status` takes only `"invalid"`, `"incomplete"`, `"unused_declaration"`, `"ok"`. `reason` takes only `"invalid"`, `"missing_dependency"`, `"unused_dependency"`, `"ok"`. The result must be independent of the order of `declared_dependencies` and must be identical when the same packet is replayed in a fresh call. An incomplete dependency list is rejected: it never returns status `"ok"`.

## Provenance

[OWNER] No evidence-register Q-row exists for Q92: the register's assignment table has rows for Q01–Q20 only, and no row is invented for Q92; reuse and gap are stated inline here. Reused directly as discipline only: E02 `flow_engine.py` supplies point-in-time causal computation from recorded inputs (here integer aggregation over the supplied series rather than reconstruction from a live stream), and E04 `aggregate.py` supplies the requirement that a definition is fixed before evaluation and that what is accounted for is explicit rather than silently dropped (here the dependency set is accounted for explicitly and omissions are rejected). E08 Bookmap exporter evidence shows recorded inputs can be replayed, but no capture field or wire format is asserted. E01/E05 Flow.42 and theory-of-operation material are not an oracle: no commercial detector is claimed to compute or certify this provenance manifest, and no equivalence or superiority claim is made. E03 `label_outcomes.py` is not cited as a source for any arithmetic here: it works in float ticks (`TICK = 0.25`, `COST = 1.0`), has no integer-cent accounting and no calendar-spread handling. Integer-cent arithmetic, the 5000-cent point value and the 1250/250 outright/spread tick split are `[OWNER]`/`[EXCHANGE]` campaign rules, never an E03 capability; this task grades a synthetic per-unit cents statistic and does not implement exchange tick arithmetic.

[OWNER] Added here and owned by this task rather than presented as market or vendor behaviour: the synthetic packet contract, the five named input channels, the conditional dependency-usage rule driven by the two include flags, the exact unreduced rational statistic with sign and zero-crossing, the classification precedence of missing over unused, the sorted list encodings and the closed status/reason vocabularies. The exercise does not reconstruct a live research pipeline or verify any commercial provenance engine.

## Boundaries

[OWNER] All packets, prices, volumes, references, fees, adjustments and dependency lists are synthetic. No real account, order, licensed market data, absorption marker corpus, discovery or holdout records are used. This provenance exercise controls no orders or capital.
[EXCHANGE] No exchange protocol or contract economics is asserted; `prices_cents` and `reference_cents` are synthetic integer cents. The 5000-cent point value and 1250/250 ES outright/spread tick split are `[OWNER]`/`[EXCHANGE]` campaign rules referenced only for integer accounting discipline, never attributed to E03, and are not graded here.
[VENDOR] Flow.42, TTW, Bookmap and Rithmic behaviour is not asserted or approximated. No equivalence or superiority claim is made.
[EMPIRICAL] No measured price, volume, fee, adjustment, dependency-set or threshold is supplied; all values are per-packet inputs, not calibrated constants.
[HYPOTHESIS] That a derived statistic must declare every input it uses, that a missing used dependency must be rejected, that a declared dependency not used must be detectable, and that the conditional flags determine dependency usage are stated premises of this synthetic exercise; the task grades faithful application of these stated rules, not the behaviour of any production lineage system.
