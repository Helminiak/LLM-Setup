# Q81 — An implementation that passes its tests but is wrong

[HYPOTHESIS] An implementation can pass every test its author wrote and still be wrong, because the tests were written against the author's own misreading of the contract and never leave the region where that misreading is invisible. A reviewer who accepts the test report as evidence cannot find such a defect. The correct review re-derives the contract, evaluates the implementation itself across its whole declared input domain, and names the smallest input at which behaviour and contract disagree.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `audit(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `audit` twice on fresh copies of each input in one process and compares both calls.

[OWNER] A packet describes one implementation under review together with the report of its own test suite. `packet` must be a dict with exactly the keys `domain`, `clauses`, `tests`.

- `domain` is a dict with exactly the keys `ticks_lo` and `ticks_hi`, both integers with `-10000 <= ticks_lo <= ticks_hi <= 10000`. The declared input domain is every integer triple `[leg, side, ticks]` with `leg` in `{0, 1}`, `side` in `{0, 1}` and `ticks_lo <= ticks <= ticks_hi` inclusive.
- `clauses` is a non-empty list of `[clause_id, guard, expr]` in evaluation order. `clause_id` is a positive integer, unique across the list. `guard` is a list of conditions, all of which must hold for the clause to match; an empty guard matches every input. A condition is `[var, op, value]` where `var` is one of `"leg"`, `"side"`, `"ticks"`, `op` is one of `"=="`, `"!="`, `"<"`, `"<="`, `">"`, `">="`, and `value` is an integer.
- `expr` is an integer expression tree: `["k", n]` with integer `n`; `["v", name]` with `name` one of `"leg"`, `"side"`, `"ticks"`; `["neg", e]`; `["add", e1, e2]`; `["mul", e1, e2]`. Any other node, any other arity, any other variable name, or a non-integer `k` is malformed.
- `tests` is a list, possibly empty, of `[test_id, input, reported_output]`. `test_id` is a positive integer, unique across the list. `input` is `[leg, side, ticks]`, three integers with `leg` in `{0, 1}`, `side` in `{0, 1}` and `ticks_lo <= ticks <= ticks_hi`. `reported_output` is an integer or the string `"no_output"`.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. [OWNER] The graded contract for the implementation under review is the exact integer function

    required(leg, side, ticks) = (ticks if side == 0 else -ticks) * rate(leg)
    rate(0) = 1250   (leg 0 is outright, side 0 is buy and side 1 is sell)
    rate(1) = 250    (leg 1 is calendar_spread)

so a sell is the exact integer negation of the same tick count on a buy, a negative `ticks` reverses the sign again, and `ticks == 0` requires 0 cents on every leg and side.

[OWNER] Malformed input. Return `"invalid"` if any of the following holds: `packet` is not a dict; its keys are not exactly the three named above; `domain` is not a dict with exactly the two named keys; a bound is not an integer; `ticks_lo > ticks_hi`; `ticks_lo < -10000`; `ticks_hi > 10000`; `clauses` is not a non-empty list; a clause is not a list of exactly three items; `clause_id` is not a positive integer or is duplicated; `guard` is not a list; a condition is not a list of exactly three items; a condition variable is not one of the three names; a condition `op` is not one of the six operators; a condition `value` is not an integer; `expr` is not a well-formed tree as defined above; `tests` is not a list; a test is not a list of exactly three items; `test_id` is not a positive integer or is duplicated; a test `input` is not a list of exactly three integers; a test `leg` or `side` is not in `{0, 1}`; a test `ticks` lies outside `[ticks_lo, ticks_hi]`; `reported_output` is neither an integer nor `"no_output"`. A malformed packet must return `"invalid"` as a value and never raise. A boolean is not an integer: `true` and `false` are rejected wherever an integer is required, including domain bounds, condition values, constants and test inputs.

[OWNER] Evaluating the implementation under review. On an input `[leg, side, ticks]`, scan `clauses` in the order given; the first clause whose guard conditions all hold fires, and the implementation's output is that clause's `expr` evaluated over `leg`, `side`, `ticks` (with the integers substituted for `"v"` nodes). If no clause fires the output is the string `"no_output"` and the fired clause id is 0. Guard conjunction is exact integer comparison; the later clauses never override an earlier match, and the clause order in the packet, not the numeric value of `clause_id`, decides which clause fires.

[OWNER] Declared tests are claims, not evidence. For every test the grader of this task recomputes the implementation's actual output at the test's `input`. A test is inconsistent when `reported_output` differs from that actual output, where `"no_output"` compares as a value against the actual output. Independently, a test blesses a defect when `reported_output` differs from `required` at that input; `"no_output"` never equals an integer, so such a test always blesses. `inconsistent_tests` lists the `test_id` values of inconsistent tests in ascending order, all of them. `tests_blessing_defect` counts blessed tests. Test inputs may repeat across different `test_id` values.

[OWNER] Domain sweep. Enumerate the declared domain in the order `leg` ascending (0 then 1), then `side` ascending (0 then 1), then `ticks` ascending from `ticks_lo` to `ticks_hi`. An input in that order is a violating input when the implementation's output differs from `required` (with `"no_output"` differing from every integer). `violating_inputs` is the total number of violating inputs over the whole domain. `untested_min` is the first input in that same order that is not the `input` of any declared test, or `[]` when every domain input is covered by a test. Minimal always means first in this enumerated order; an implementation that reports the last, the largest `ticks`, the smallest `clause_id` or a witness outside the domain is wrong.

[OWNER] Return exactly `{"status": string, "defect": string, "witness": list, "witness_clause": int, "observed": int or "no_output", "expected": int, "inconsistent_tests": list, "tests_blessing_defect": int, "violating_inputs": int, "untested_min": list}`. A malformed packet returns status `"invalid"` with `defect` `"none"`, `witness` `[]`, and every integer field 0 and every list empty.

[OWNER] Apply these rules in order; the first that applies decides the status. `inconsistent_tests`, `tests_blessing_defect`, `violating_inputs` and `untested_min` are always computed as above for every packet that is not `"invalid"`.

1. A malformed packet returns `"invalid"` as listed above, before any other rule.
2. If at least one declared test is inconsistent, the status is `"report_inconsistent"`: the claim that the implementation passes its tests is itself false, and no later rule may override that. `witness` is the `input` of the inconsistent test with the smallest `test_id`, `witness_clause` is the clause id fired at that input (0 if none), `observed` is the actual output there, `expected` is `required` there, and `defect` is `"none"`. A defect elsewhere in the domain does not change this status.
3. Otherwise, if there is at least one violating input, the status is `"defective"`: `witness` is the first violating input in the enumerated order, `witness_clause` is the clause id fired there (0 if the output is `"no_output"`), `observed` is the implementation's output there (an integer, or `"no_output"`), `expected` is `required` at the witness, and `defect` is classified below.
4. Otherwise the status is `"conforming"`: `defect` is `"none"`, `witness` is `[]`, `witness_clause` is 0, `observed` is 0 and `expected` is 0, while `inconsistent_tests` is `[]`, `tests_blessing_defect` and `violating_inputs` are 0, and `untested_min` is still reported.

[OWNER] `defect` vocabulary, classified at a `"defective"` witness, with precedence in this order:

- `"no_output"` when the implementation produces `"no_output"` at the witness.
- `"leg_rate_confusion"` when `ticks != 0`, `observed` equals `sign * ticks * rate(1 - leg)` where `sign` is 1 for side 0 and -1 for side 1, and that value differs from `expected` — the other leg's tick value was used.
- `"sign_ignored"` when `ticks != 0`, `observed` equals `ticks * rate(leg)` and that value differs from `expected` — the sell sign was dropped.
- `"sign_inversion"` when `expected != 0` and `observed == -expected`.
- `"other_value"` otherwise.

[OWNER] The value `"none"` is also part of the vocabulary only for statuses `"invalid"`, `"report_inconsistent"` and `"conforming"`; it is never produced at a `"defective"` witness.

[OWNER] `status` takes only `"invalid"`, `"report_inconsistent"`, `"conforming"`, `"defective"`. A review that reports `"defective"` for every packet, or invents a witness that is not in the domain or does not violate `required`, is wrong; a conforming implementation must be returned as `"conforming"` with no witness. The answer is independent of any mutable state carried between calls: two calls on fresh copies of the same packet must return equal results.

## Provenance

[OWNER] The evidence register has no row for Q81: its Q-table covers Q01–Q20 only, and Q81–Q100 rows are bookkeeping that has not been done. Reuse and gap are therefore stated inline rather than cited to an invented row. Reused as methodology only, not as graded values: E04 (`aggregate.py`) — the discipline that a predeclared definition is fixed before evaluation and that a claim is not established merely because nothing observed contradicts it; here the contract is fixed before the implementation is examined and a declared test report is treated as a claim to be re-derived, not evidence. E02 (`flow_engine.py`) — point-in-time evaluation of the record that was produced, reused only as the principle that the reviewer recomputes behaviour from the implementation itself rather than trusting an account of it. No contribution is drawn from E01, E05–E10: no vendor component, detector, wire protocol or calibration is asserted. Float-tick labeller conventions elsewhere in our evidence tree are deliberately not used as a source for the cents arithmetic; the integer-cent, 5000-cent point value and 1250/250 tick split rules are stated above under their own `[EXCHANGE]` and `[OWNER]` tags.

[OWNER] The integer ES economics are campaign requirements, not capabilities of our existing labeller: the 5000-cent point value and the 1250/250-cent outright/calendar-spread tick split are derived from the CME ES contract specification recorded in BASELINE.md and are tagged `[EXCHANGE]` above; integer-only arithmetic is `[OWNER]`. Added here, and owned by this task rather than presented as market or vendor behaviour: the synthetic clause/guard/expression language, the finite declared input domain and its enumeration order, the rule that the first matching clause fires, the treatment of a declared test report as an unverified claim with `inconsistent_tests` and `tests_blessing_defect`, the minimal-witness and `witness_clause` encodings, the closed `defect` vocabulary with its precedence, and the closed `status` vocabulary with its precedence.

## Boundaries

[OWNER] All packets, domains, clause programs, expressions and test reports are synthetic stand-ins for an implementation under review. No real repository, vendor binary, source file from another assignment, licensed market data, absorption marker corpus, discovery or holdout record is used. This task controls no orders or capital. The clause and expression languages are this task's own fixture notation and are outside any real programming language's semantics.

[EXCHANGE] ES point value, outright minimum tick and calendar-spread minimum tick follow the CME ES contract specification recorded in BASELINE.md; the tick-to-cent factors 5000 (point), 1250 (outright) and 250 (calendar spread) are derived from that table. No exchange rule about testing practice, code review or defect classification is asserted.

[VENDOR] No commercial detector, Flow.42 component, TTW detector, Bookmap or Rithmic behaviour is asserted or approximated, and no equivalence or superiority claim is made. The register records no verified vendor review or test-generation behaviour in E01–E10.

[EMPIRICAL] No measured defect rate, test-coverage distribution or frequency of wrong-but-passing implementations in our code is supplied. Domain bounds, clause counts and test counts are per-packet inputs, not calibrated constants.

[HYPOTHESIS] That an implementation's declared tests may systematically share an author's misreading, that the contract can be stated completely enough for a finite exhaustive sweep over a small declared domain, and that the first violating input in a stated order is the right witness are unvalidated premises of this synthetic exercise. The task grades faithful application of the stated rules, not whether any real implementation is defective.
