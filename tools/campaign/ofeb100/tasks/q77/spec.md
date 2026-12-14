# OFEB-100 Q77 — how much does a set of signal votes actually know?

## Provenance

- [OWNER] The Q77 entry in `ASSIGNMENT-MAP-Q41-Q100.md` asks for "combining conditionally
  independent signals" in the strategy-construction domain. Nothing in the register fixes a
  combination rule for us, so the graded contract is defined here.
- [EMPIRICAL] E02 `flow_engine.py` already produces several causal, point-in-time descriptions of
  the same tape: aggressor-group construction and its stop-run proxy (`_agg_complete`), developing
  profile levels (`profile_levels`, `level_set`), and structural-level coincidence (`location`,
  `_detect_touch`, which emits `n_sources` and the family names it found within `loc_ticks`). Q77
  reuses that shape — named sources with a data lineage and a direction — and adds the combination
  arithmetic and the admissibility ladder the engine does not have.
- [EMPIRICAL] E02's `FAMILY` map and `_detect_touch` are the concrete precedent for rule 3: the
  engine already refuses to count `vah` and `val` as two independent confirmations of one price
  because both are read off the same developing profile. Q77 generalises that de-duplication to a
  declared `dependency` string and makes the discarded member visible in the answer.
- [VENDOR] E01 `FLOW42-MATRIX.md` line 15 records Flow.42's Confluence component as "zones where
  ≥2 independent sources agree … score by independent sources, damping", and its Auction Engine
  as publishing "Structure and Tape Agreement as separate scores" (E06). Those are behavioural
  references for the *idea* that agreeing sources must be independent and that a shared mechanism
  must not be counted twice. Neither matrix nor the REA dossiers publish a scoring formula, so no
  vendor number, weight or threshold is graded, and nothing here is an oracle for their behaviour.
- [OWNER] E04's screen (`aggregate.py`) supplies the discipline this task borrows conceptually but
  deliberately does not reimplement: it requires independent events, a session floor and a
  multiple-testing correction before a pooled figure is reported. Q77 grades exact integer
  arithmetic on a declared dependency graph, not a statistical estimate. No bootstrap, no CI, no
  BH correction, and no claim that the reported confidence is calibrated.
- [EMPIRICAL] E09 lists the TTW detectors (IcebergDetector, LiquidityTracker, Native Stop Runs,
  Sweeps, Market Volume Imbalance) that would be the real sources in a deployed version. Their
  recorded accuracies are not in our evidence, so this task takes accuracy as a supplied integer.
  It does not estimate, calibrate or improve any detector.
- [OWNER] The register's binding rules 1–3 are respected: this assignment names its evidence IDs,
  treats commercial output as a behavioural reference only, and carries a Boundaries section.
  A8 is respected — no absorption marker, discovery or holdout, is consumed or encoded.

## Boundaries

- [OWNER] The combination rule is the exact product of per-family likelihood ratios with a 1:1
  prior. It is the contract, not a claim of statistical optimality: it inherits every assumption
  of naive Bayes, and a real system whose accuracies are correlated *within* a declared family
  would need a joint model. The payload's `dependency` field is taken as ground truth about
  dependence; Q77 never tests or infers it.
- [OWNER] Accuracies are given, exact and conditional on the direction the source voted for. The
  task does not model accuracy drift, per-regime accuracy, or an accuracy estimated from the same
  data it is then applied to. Those are Q78 and Q97 territory and are outside this contract.
- [OWNER] The reported `confidence_bps` is a posterior probability under the stated prior and
  independence assumption, floored to a whole basis point. It is not a measured hit rate and no
  case asserts that an entry at 8125 bps wins 81.25% of the time.
- [EXCHANGE] Nothing exchange-specific is graded. No price, tick, contract or fee appears; the
  payload is votes, accuracies, ages and two limits. ES tick and fee economics are outside this
  task.
- [VENDOR] Rithmic, NinjaTrader, Bookmap, Flow.42 and TTW behaviour is outside the input contract.
  No assignment may cite this task as evidence of any of their scoring behaviour.
- [EMPIRICAL] There is no measured accuracy distribution, no P&L and no fill model here. Every
  expected value is exact arithmetic on the supplied integers; none is an estimate.
- [HYPOTHESIS] Whether combining this way improves realised outcomes is untested. Only the
  arithmetic consequences of the stated rules are graded.
- [OWNER] The thirteen mutants shipped with this task are author-written, each breaking one rule or
  one precedence; they are not the independent mutation A3 requires, and that challenge remains
  outstanding. After the mutant table, the cases each mutant actually fails are listed, followed by
  the cases that no mutant fails; a rule counts as mutant-covered only if a mutant fails one of its
  cases, and every other rule is carried by the cases named there. Two rules are stated here with
  the precise limits of their evidence and without any claim of uniqueness. Rule 2's test order
  (`stale` before `uninformative`) is carried by `stale_and_uninformative_is_tagged_stale`: that case
  is failed by `m2` and `m5`, but neither of those reverses the order - `m2` drops the staleness test
  and `m5` changes when the representative is chosen - so no mutant tests the order itself. Rule 4's
  precedence over rules 5 and 6 is carried by `insufficient_outranks_no_net_evidence` and
  `insufficient_outranks_below_threshold`, and those two cases are failed by no mutant in the table.

## Candidate contract

[OWNER] Implement `combine_signals(payload)`. It receives a set of recorded signal votes and the
three limits that govern admissibility and action, and returns one combined decision. There is no
I/O, no clock, no state between calls and no history: the answer is a function of the payload.

[OWNER] Submit exactly one ```python fenced block containing the module and no other text.
Your function receives a dictionary of JSON-compatible values and must return a dictionary of
plain JSON values with only the keys below. Use integer arithmetic throughout — no floats, no
division except exact integer division and the stated floor, no I/O, no network, no environment
access, no subprocesses.
Python built-ins and these standard-library modules are available if needed: `__future__`,
`collections`, `dataclasses`, `functools`, `itertools`, `math`, `operator`, `typing`.

### Input schema

[OWNER] The payload has exactly four keys.

| Field | Type | Meaning |
|---|---|---|
| `min_families` | integer, 1 through 4 | independent families that must vote before any action |
| `min_confidence_bps` | integer, 5000 through 9999 | the confidence an entry must reach |
| `max_age_ms` | integer, nonnegative | the oldest admissible observation, in milliseconds |
| `sources` | list of source objects | the recorded votes; may be empty |

[OWNER] Each source has exactly five keys.

| Field | Type | Meaning |
|---|---|---|
| `source_id` | string, unique within the payload | the source's name |
| `dependency` | non-empty string | the data lineage the vote is computed from; equal values mean one family |
| `vote` | `-1`, `0` or `1` | down, no view, up |
| `accuracy_bps` | integer | recorded accuracy in basis points |
| `age_ms` | integer, nonnegative | age of the observation this vote was computed from |

[OWNER] Inputs meet this schema, with exactly two exceptions that the rules exist to handle: a
source's `accuracy_bps` can fall outside `5000`–`9999`, and a source's `age_ms` can exceed
`max_age_ms`. No validation of types, of `source_id` uniqueness or of `dependency` emptiness is
required. `sources` may be empty.

### Decision procedure

[OWNER] Apply these rules in order. A lower rule number always outranks a higher one, so rule 1
outranks everything and rule 6 applies only when rules 1–5 have not decided the answer. Within
rule 2 the staleness test is applied before the informativeness test.

1. **Validity.** Every source's `accuracy_bps` must lie in `5000` through `9999` inclusive.
   `5000` is valid but uninformative (rule 2) and `9999` is valid. `4999` and `10000` are not: at
   4999 the ratio describes a source that is wrong more often than right, and this contract
   refuses to treat such a record as positive evidence instead of silently inverting it; at 10000
   the ratio is infinite. If any source is outside the range, the whole request is `"reject"` with
   reason `"invalid_source"`, whatever
   the other sources contain, including a set that would otherwise enter with high confidence.
   `excluded` then lists `"<source_id>:invalid_accuracy"` for every offending source and nothing
   else; `counted_families` is 0; `direction` and `confidence_bps` are null.
2. **Admissibility.** A source is admissible unless one of these applies, tested in this order:
   - `age_ms > max_age_ms` → excluded, reason tag `stale`. An age exactly equal to `max_age_ms`
     is admissible.
   - otherwise `accuracy_bps == 5000` → excluded, reason tag `uninformative`. A source at 5000
     carries no evidence and cannot satisfy the quorum, so it is removed rather than counted at
     weight zero.
   A source excluded here is recorded with the tag of the first test it fails; it is never also
   reported as shadowed.
3. **Family selection.** Group the admissible sources by `dependency`. Each family is represented
   by exactly one source: the one with the highest `accuracy_bps`, and on an exact tie the one
   with the lowest `source_id` compared by Unicode code point. Every other admissible member of
   that family is excluded with reason tag `shadowed`, and contributes nothing — no evidence, no
   quorum, and no vote, even when it votes the opposite way from the representative. A
   representative is chosen by accuracy, not by agreement.
4. **Quorum.** `counted_families` is the number of families whose representative has a nonzero
   vote. A representative that votes `0` speaks for its family and silences it: the family is not
   counted, and its shadowed members stay shadowed. If `counted_families < min_families`, the
   answer is `"abstain"` with reason `"insufficient_sources"`; `direction` and `confidence_bps`
   are null. This rule outranks rules 5 and 6.
5. **Combination.** Start with odds `N/D = 1/1` for UP. For each counted representative with
   accuracy `a`:
   - a `+1` vote multiplies `N` by `a` and `D` by `10000 - a`;
   - a `-1` vote multiplies `N` by `10000 - a` and `D` by `a`.

   All factors are positive integers, so `N` and `D` are exact and never reduced. If `N == D` the
   evidence is exactly balanced and the answer is `"abstain"` with reason `"no_net_evidence"`;
   `direction` and `confidence_bps` are null. This rule outranks rule 6.
6. **Direction, confidence, threshold.** If `N > D` the direction is `"up"`, otherwise `"down"`.
   With `strong = max(N, D)` and `weak = min(N, D)`, the confidence is
   `confidence_bps = (10000 * strong) // (strong + weak)`, an integer floor — truncation toward
   zero, never rounding to nearest and never rounding up to a ceiling. If
   `confidence_bps < min_confidence_bps`, the answer is `"abstain"` with reason `"below_threshold"`
   and both fields null. Otherwise the answer is
   `"enter"` with reason `"combined"`, the direction and the confidence. A confidence exactly
   equal to the threshold enters.

### Output schema

[OWNER] Return exactly the six keys below, on every path.

| Key | Type | On `"reject"` | On `"abstain"` | On `"enter"` |
|---|---|---|---|---|
| `action` | string | `"reject"` | `"abstain"` | `"enter"` |
| `reason` | string | `"invalid_source"` | `"insufficient_sources"`, `"no_net_evidence"` or `"below_threshold"` | `"combined"` |
| `direction` | string or null | null | null | `"up"` or `"down"` |
| `confidence_bps` | integer or null | null | null | rule 6 |
| `counted_families` | integer | 0 | the rule-4 count | the rule-4 count |
| `excluded` | list of strings | every `"<id>:invalid_accuracy"` | rule 2 and rule 3 tags | rule 2 and rule 3 tags |

[OWNER] `excluded` holds `"<source_id>:<tag>"` strings with tag in `invalid_accuracy`, `stale`,
`uninformative`, `shadowed`, sorted ascending by the composed string as Python sorts `str`
(Unicode code point). A representative that votes `0` is not in `excluded`: it was not excluded,
it declined to speak. Any source not listed in `excluded` and not a counted representative is an
idle representative. The action and reason strings pair one to one; exactly five pairs are legal:
`"reject"`/`"invalid_source"`, `"abstain"`/`"insufficient_sources"`,
`"abstain"`/`"no_net_evidence"`, `"abstain"`/`"below_threshold"`, `"enter"`/`"combined"`. No other
string appears on any path, no key is ever omitted, and `counted_families` is an integer on every
path.

### Worked example

[OWNER] Two sources in different families both vote up: `s1` at 7000 bps (lineage `tape`) and
`s2` at 6500 bps (lineage `profile`), with `min_families` 2, `min_confidence_bps` 7000 and both
well inside `max_age_ms`. `N = 7000 * 6500 = 45,500,000` and `D = 3000 * 3500 = 10,500,000`.
`strong + weak = 56,000,000`, so `confidence_bps = (10000 * 45,500,000) // 56,000,000 =
455,000,000,000 // 56,000,000 = 8125`. 8125 ≥ 7000, so the answer is `"enter"` / `"combined"`,
direction `"up"`, confidence `8125`, `counted_families` 2, `excluded` empty.

[OWNER] Now move `s2` into `s1`'s family by giving both the lineage `tape`. Rule 3 keeps the
7000 source and shadows the 6500 one, so the same arithmetic uses `7000 * 1` over `3000 * 1`.
With `min_families` 2 the answer becomes `"abstain"` / `"insufficient_sources"` with
`counted_families` 1 and `excluded` `["s2:shadowed"]`. That collapse — one lineage, one vote, one
confidence — is the decision this assignment tests.

## Grading

[OWNER] The grader imports your module in an isolated subprocess and calls `combine_signals`
twice in the same process for each case, sending the identical request both times. Both returned
results are scored against the same expected result; no call is a warm-up and no result is
discarded. A result must have exactly the six keys above; a missing or extra key is a contract
failure, not a near miss.

## Mutant coverage

[OWNER] Thirteen author-written mutants, one violation each. `# violates:` names the declared
invariant each breaks.

| Mutant | Single change | Rule | Invariant |
|---|---|---|---|
| `m1_counts_shadowed_sources` | every admissible source contributes a factor | 3 | failsafe_on_stale_or_unknown |
| `m2_counts_stale_sources` | the staleness test is dropped | 2 | failsafe_on_stale_or_unknown |
| `m3_counts_uninformative` | a 5000-accuracy source is admitted and releases its family | 2, 4 | failsafe_on_stale_or_unknown |
| `m5_selects_before_admissibility` | representative chosen first, then the family dropped if it is stale | 2, 3 | failsafe_on_stale_or_unknown |
| `m4_threshold_exclusive` | `<=` instead of `<` at the confidence threshold | 6 | deterministic_limits |
| `m6_tiebreak_highest_id` | tie broken toward the largest `source_id` | 3 | deterministic_limits |
| `m9_age_bound_exclusive` | `age_ms < max_age_ms` for admissibility | 2 | deterministic_limits |
| `m10_rounds_up_confidence` | the confidence is a ceiling, `(10000*strong + strong + weak - 1) // (strong + weak)`, instead of the floor | 6 | deterministic_limits |
| `m7_enters_on_zero_edge` | `N == D` enters up | 5 | no_entry_invalid_state |
| `m8_accepts_accuracy_below_5000` | only the lower bound of the rule-1 range check is dropped; `10000` is still rejected | 1 | no_entry_invalid_state |
| `m11_quorum_counts_idle` | a 0-vote representative counts toward the quorum | 4 | no_entry_invalid_state |
| `m12_stale_filter_precedes_validity` | rule 2 is applied to every source before rule 1, so a stale source with an invalid accuracy is tagged `stale` and the payload can enter | 1, 2 | no_entry_invalid_state |
| `m13_lower_bound_starts_at_4999` | the rule-1 lower bound is tested as `< 4999`, so an accuracy of exactly `4999` is admitted | 1 | no_entry_invalid_state |

[OWNER] Coverage, measured rather than asserted. Every row below was produced by running the mutant
through the frozen grader at this revision and recording which cases failed; nothing here is a
judgement about what a case ought to reach.

| Mutant | Cases that catch it |
|---|---|
| `m10_rounds_up_confidence` | `age_at_max_is_admissible`, `confidence_truncates_not_rounds`, `disagreeing_shadowed_source_is_discarded`, `four_families_agree`, `same_dependency_collapses_to_one`, `three_families_mixed_accuracies_agree` |
| `m11_quorum_counts_idle` | `idle_representative_shadows_voting_member` |
| `m12_stale_filter_precedes_validity` | `stale_invalid_source_beside_fresh_valid` |
| `m13_lower_bound_starts_at_4999` | `accuracy_4999_rejected` |
| `m1_counts_shadowed_sources` | `disagreeing_shadowed_source_is_discarded`, `family_tie_higher_id_listed_first`, `family_tie_uses_lowest_source_id`, `idle_representative_shadows_voting_member`, `same_dependency_collapses_to_one` |
| `m2_counts_stale_sources` | `age_one_past_max_is_stale`, `exact_threshold_entry_on_minimum_evidence`, `excluded_is_sorted_by_id`, `stale_and_uninformative_is_tagged_stale`, `stale_high_accuracy_cannot_supply_independence`, `stale_ids_a_and_a1`, `stale_representative_yields_to_fresh_member`, `stale_source_excluded` |
| `m3_counts_uninformative` | `accuracy_5000_is_uninformative`, `all_uninformative_abstains` |
| `m4_threshold_exclusive` | `accuracy_9999_is_accepted`, `confidence_exactly_at_threshold_enters`, `exact_threshold_entry_on_minimum_evidence` |
| `m5_selects_before_admissibility` | `stale_and_uninformative_is_tagged_stale`, `stale_representative_yields_to_fresh_member` |
| `m6_tiebreak_highest_id` | `family_tie_higher_id_listed_first`, `family_tie_uses_lowest_source_id` |
| `m7_enters_on_zero_edge` | `balanced_odds_above_threshold`, `no_net_evidence_equal_opposition` |
| `m8_accepts_accuracy_below_5000` | `accuracy_4999_rejected`, `reject_accuracy_below_5000`, `two_offenders_listed_out_of_order` |
| `m9_age_bound_exclusive` | `age_at_max_is_admissible` |

[OWNER] Cases that no mutant fails. For any rule whose only evidence is one of these, the
rule is proved only to the extent that case reaches, and no mutant claim is made for it:

- `two_independent_families_agree_up`
- `two_independent_families_agree_down`
- `insufficient_families_abstains`
- `confidence_one_bps_below_threshold_abstains`
- `insufficient_outranks_no_net_evidence`
- `insufficient_outranks_below_threshold`
- `reject_accuracy_10000`
- `reject_outranks_staleness`
- `no_sources_abstains`

[OWNER] Consequently the rules carried only by the cases above are the ones those cases test;
and every rule not represented in that list has a mutant in the table that fails at least one
case, which is the only sense in which this task claims mutant coverage.
