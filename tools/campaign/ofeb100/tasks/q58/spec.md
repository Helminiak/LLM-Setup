# Q58 — A family of variants must survive multiple-comparison control

[HYPOTHESIS] One of many tried variants clears the predeclared rate target uncorrected, and the desk presents it as the edge. A family of variants is declared before screening; apply exact Benjamini-Hochberg control over the whole declared family and report which variants are discoveries, which are retained, which are too thin to test, and the exact tick economics of the discoveries.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `screen(packet)`. Use integer arithmetic only: no floats, no fractions, no division, no rounding, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `screen` on fresh copies of each input twice in one process and compares both calls.

[OWNER] Input is a dict with these keys. All numbers are integers. Lists may be unordered.

- `q_num` and `q_den` are the predeclared false-discovery-rate target as the exact rational `q_num / q_den`. `q_den > 0` and `0 <= q_num <= q_den`. Equality `q_num == q_den` is permitted.
- `min_events` is the predeclared sample floor, a non-negative integer.
- `family` is a non-empty list of `[variant_id, leg, edge_ticks, events, p_num, p_den]`. `variant_id` is a positive unique integer. `leg` is `"outright"` or `"calendar_spread"`; any other value is an unknown leg. `edge_ticks` is the signed net excess per event in ticks, already net of costs. `events` is a positive count. `p_num` and `p_den` are the exact uncorrected one-sided p-value `p_num / p_den` with `p_den > 0` and `0 <= p_num <= p_den`. The sign of `edge_ticks` never affects the screen; the p-value is taken as given.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. The tick value in cents for `leg` is outright 1250, calendar_spread 250.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "family_size": int, "cutoff_rank": int, "rejected": list, "retained": list, "thin": list, "rejected_cents": int}`. For each early return `family_size`, `cutoff_rank` and `rejected_cents` are 0 and the three lists are empty.

1. Return `"invalid"` if `q_den <= 0`, or `q_num < 0`, or `q_num > q_den`, or `min_events < 0`, or `family` is empty, or any variant has `variant_id <= 0`, a duplicate `variant_id`, `events <= 0`, `p_den <= 0`, `p_num < 0`, or `p_num > p_den`.
2. Return `"unknown_leg"` if any variant has a `leg` that is neither `"outright"` nor `"calendar_spread"`. Precedence is `"invalid"` before `"unknown_leg"`.
3. `m`, the family denominator, is `len(family)`: every declared variant counts, including variants that are too thin to test and variants whose `edge_ticks` is not positive. A variant is `thin` when `events < min_events` (strictly fewer); it belongs to `thin`, is never tested and is never rejected or retained. Every other variant is tested. `family_size` is `m`.
4. Order the tested variants by p-value ascending, comparing `p_num / p_den` exactly by cross multiplication, breaking equal p-values by ascending `variant_id`. The tested variant at position `r` (1-based) satisfies the Benjamini-Hochberg condition against the whole family when
   `p_num * m * q_den <= r * q_num * p_den`.
   Equality holds: a p-value exactly on the threshold satisfies it. `cutoff_rank` is the largest `r` satisfying the condition, or 0 if none does. Reject every tested variant at position `r <= cutoff_rank`; the tested variants at positions `r > cutoff_rank` are retained.
5. `rejected_cents` is the exact integer sum over rejected variants of `edge_ticks * events * tick_cents`, where `tick_cents` is 1250 for `"outright"` and 250 for `"calendar_spread"`. It may be negative.
6. Return `"discoveries"` if `rejected` is non-empty, otherwise `"none"`. `rejected`, `retained` and `thin` list variant IDs ascending. Every non-early variant appears in exactly one of `rejected`, `retained`, `thin`, so `len(rejected) + len(retained) + len(thin) == len(family)`. The result is independent of the order of `family`.

[OWNER] `status` takes only `"invalid"`, `"unknown_leg"`, `"discoveries"`, `"none"`.

## Provenance

[OWNER] Q58 register entry — E04 `aggregate.py` establishes the F4 multiple-testing method reused here: a family of tests is screened with Benjamini-Hochberg step-up control, and the acceptance standard A6 requires that this correction is reused and not replaced by a simpler screen. E04 also supplies the minimum-n sample floor, reused as the `min_events` thin lane. E03 `label_outcomes.py` supplies the notion that net excess is already net of costs, so `edge_ticks` needs no further cost deduction. E17 register note (Q17) records BH and the screen as verified reuse.

[OWNER] Added here are the exact integer cross-multiplied BH threshold with an inclusive boundary, the explicit declaration that the family denominator covers the whole declared family including thin and non-positive-edge variants, the thin lane kept inside the denominator, the precision requirement that forbids float or rounded thresholds, the tick-value-per-leg cents accounting of discoveries, the exact cutoff rank witness, and the deterministic ascending output ordering.

## Boundaries

[OWNER] All packets, variants, p-values, events and economics are synthetic. No real licensed market data, marker corpus, discovery or holdout records are used. This task controls no orders or capital and asserts no predictive truth about any variant.
[EXCHANGE] ES point value, outright minimum tick and calendar-spread minimum tick follow the CME ES contract specification recorded in BASELINE.md.
[ESTABLISHED] Benjamini-Hochberg step-up control and the multiple-testing inflation of apparent significance are standard statistical results, as recorded in BASELINE.md.
[VENDOR] No commercial detector behaviour, equivalence or superiority is asserted.
[EMPIRICAL] No measured false-discovery rate or variant family from our data is supplied; the p-values are synthetic premises.
[HYPOTHESIS] That the supplied p-values are valid one-sided tests fixed before screening is an unvalidated premise of this synthetic exercise.
