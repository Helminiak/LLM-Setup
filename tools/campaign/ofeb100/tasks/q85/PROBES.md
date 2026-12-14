# q85 corrective probes — audit card t_c938fb6d

Three audit findings were corrected. Findings 1 and 2 are case gaps: the packet tracked a single
order with no starting position and no authoritative position balance, so the declared invariants
`no_unintended_reversal` and `position_reconciliation` could not be violated in a way any fixture
could detect. The contract now carries `position_before` (authoritative signed position before the
order) and `position_balance` (authoritative signed position at `as_of`); rule 7 makes the absolute
overfill refusal the rule that prevents an unintended position reversal, and rule 8 reconciles the
reconstructed position (`position_before ± filled_qty`) against `position_balance`, returning
`inconsistent` / `position_mismatch` on disagreement. Output schema is unchanged.

Counts are assertions from `protocol.check` (the grader's own envelope), two calls per case.
Pre-fix set: 82 cases, 164 planned assertions. Post-fix set: 87 cases, 174 planned assertions.
Each violating implementation is a permanent mutant under `mutants/`. The same mutant file was run
against the pre-fix task and the corrected task; it tolerates the two new packet keys by defaulting
them when absent, so it executes (rather than erroring) on pre-fix fixtures.

| Defect | Violating implementation | Before | After | Discriminating case |
|---|---|---|---|---|
| Overfill checks did not test unintended position reversal | `mutants/m61_overfill_accepts_position_reversal.py` (accepts an otherwise-overfilling fill when it flips the signed position) | before: 0/164 assertions (0/82 cases) | after: 2/174 assertions (2/87 cases) | `risk_overfill_would_reverse_position` |
| Order remainders did not verify authoritative position reconciliation | `mutants/m62_position_balance_ignored.py` (skips the `position_balance` comparison) | before: 0/164 assertions (0/82 cases) | after: 2/174 assertions (2/87 cases) | `risk_position_balance_mismatch` |
| E04 attributed a statistical screen to the event-accounting rule | none — documentation assertion (see below) | attributed to E04 | restated as `[OWNER]` | `CITATIONS.json` |

## Detail

1. **Unintended position reversal.** `risk_overfill_would_reverse_position` has `position_before`
   `5`, a sell order of quantity `5`, a fill of `3` (position `+2`) and a further fill of `3`.
   Remaining is `2`, so the second fill is an overfill and must return `inconsistent` / `overfill`
   (all-zero dict), whatever `position_balance` says; here `position_balance` is `-1`, the reversed
   position the venue would report. m61 accepts the fill because it flips the sign from `+2` to
   `-1`, and then reconciles to `-1`, returning `ok` with `filled_qty` `6` and `remaining_qty`
   `-1`. Every existing fixture has `position_before` `0`, so m61 matched all 82 pre-fix cases
   (0/164); with the new case it fails only `risk_overfill_would_reverse_position` (calls 1 and 2,
   2/174). `spec.md` and the `task.json` prompt now state the overfill refusal is absolute and
   prevents the reversal, with this worked example.

2. **Authoritative position reconciliation.** `risk_position_balance_mismatch` has
   `position_before` `2`, a buy order of quantity `5`, one fill of `2` then `cancel` (otherwise
   `ok`, `filled_qty` `2`, `remaining_qty` `3`), and `position_balance` `5`. The implied position
   is `2 + 2 = 4`, not `5`, so the reconstruction must return `inconsistent` /
   `position_mismatch`. m62 ignores `position_balance` and returns `ok`. m62 matched all 82
   pre-fix cases (0/164); with the new case it fails only `risk_position_balance_mismatch` (calls
   1 and 2, 2/174). `positive_position_reconciliation_exact` (`position_before` `-2`, buy fill
   `5`, `position_balance` `3`) keeps the equality path and sign of a crossing position tested,
   and `invalid_position_before_string` / `invalid_position_balance_bool` cover the new validation
   conditions. All 82 pre-fix expected dicts are byte-identical under the corrected reference.

3. **E04 attribution.** Register row quoted from `EVIDENCE-REGISTER.md`:

   > | E04 | Predeclared F4 screen | `/home/joe/DR100/program/ttw/engine/aggregate.py` | sha256 `056c8c56…` | n ≥ min-n pooled independent events, events in ≥6 sessions, positive pooled excess **and** positive leave-one-session-out minimum at every stop, ≥70 % of sessions positive, keep ≤5, session-block bootstrap CI, Benjamini–Hochberg, plus a `--i-have-frozen-the-definitions` gate before validation or holdout data may be touched |

   That row supports a statistical multiple-testing screen (sample floors, session spread, pooled
   excess, leave-one-session-out minimum, bootstrap CI, Benjamini–Hochberg, a definitions-freeze
   gate). It does not support any event-accounting rule: nothing in the row states that a defined
   universe is accounted for rather than silently dropped, and none of its fields defines
   duplicate collapse, audit-cutoff visibility, venue-sequence ordering or sequence-gap refusal.

   Corrected text in `spec.md` Provenance (identical text in the `task.json` prompt):

   > E04 `aggregate.py` is a predeclared statistical screen: `n >= min-n` pooled independent events, events in at least 6 sessions, positive pooled excess and positive leave-one-session-out minimum at every stop, at least 70 % of sessions positive, keep at most 5, session-block bootstrap confidence intervals, Benjamini–Hochberg, and a `--i-have-frozen-the-definitions` gate before validation or holdout data is touched. E04 supports none of the event-accounting rule used here: that row does not establish that a defined universe is accounted for rather than silently dropped, and none of its screen fields defines duplicate collapse, audit-cutoff visibility, venue-sequence ordering or sequence-gap refusal. The accounting rule (every visible record is either applied, counted as a duplicate or counted as future, and a missing sequence number is refused explicitly) is therefore `[OWNER]`-defined in this task and is not attributed to E04; E04 is cited only as an unrelated example of a frozen-definition statistical screen outside the graded interface.

`python3 tools/campaign/ofeb100/validate_assignment.py q85` prints `VALIDATED`.
