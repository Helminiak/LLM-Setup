# Q79 audit-remediation probes

Validator command: `python3 tools/campaign/ofeb100/validate_assignment.py q79`
Result: `VALIDATED` (all mutants caught, deterministic).

## Provenance defect 1 — E03 cited for integer-cent accounting

Register line quoted verbatim from `EVIDENCE-REGISTER.md` (E03 row):

> **Prices and costs are float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and the labeller contains no integer-cent accounting and no calendar-spread handling**: integer-cent arithmetic, 5000-cent point value and the 1250/250 tick split are an `[OWNER]` OFEB requirement, not an E03 capability, and no task may cite E03 for them

Register known-pattern note quoted verbatim:

> **Citing E03 for integer-cent arithmetic.** `label_outcomes.py` uses float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`), no cents and no calendar-spread handling. Integer cents, the 5000-cent point value and the 1250/250 tick split are a campaign `[OWNER]` rule. Cite them to `[OWNER]` / `[EXCHANGE]`, never to E03.

Removed overclaim (before):

> E03 `label_outcomes.py` — integer ticks and exact integer cents accounting, reused as the rule that tick-to-cent conversion is exact integer multiplication by the leg's tick value.

Corrected text (after, in `spec.md` `## Provenance`):

> E03 `label_outcomes.py` is cited for context only: the register row establishes an outcome labeller whose prices and costs are float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`), with no integer-cent accounting and no calendar-spread handling. It therefore supports only the general point-in-time outcome-labelling context and does not support integer-cent arithmetic, the 5000-cent point value or the 1250/250 tick split; those are an `[OWNER]` requirement and an `[EXCHANGE]` ES contract-economics fact, as stated under Contract and Boundaries, never an E03 capability.

## Provenance defect 2 — missing "no register row" statement

Register known-pattern note quoted verbatim:

> **Citing a `Qnn` register row that does not exist.** The Q-table above has rows for **Q01–Q20 only**. There is no Q21–Q100 row. A task whose domain has no row must say so explicitly in its Provenance ("no register row; reuse and gap stated inline") rather than inventing one.

Added in `spec.md` `## Provenance`:

> Q79 has no register row: the register's by-assignment table carries rows for Q01–Q20 only, so the reuse and gap for this Stage-3/4 assignment are stated inline here rather than attributed to an invented Q79 row.

## Behavioural probes

Each probe is a violating implementation, run against the suite through the real grader
(`protocol.check`). "Before" is the pre-remediation 25-case suite (50 assertions, two repeat
calls per case); "after" is the remediated 29-case suite (58 assertions). Each probe is kept as a
permanent mutant under `mutants/`.

| probe | violating implementation | before | after | permanent mutant |
|---|---|---|---|---|
| pairs truncated to first pair | `pairs = pairs[:1]` | 0/50 (pass) | 2/58 (fails `boundary_three_survivors_three_pairs`) | `m9.py` |
| explanation_id <= 0 check removed | validation omits `explanation_id <= 0` | 0/50 (pass) | 2/58 (fails `negative_invalid_explanation_id_nonpositive`) | `m10.py` |
| observation feature_id <= 0 check removed | validation omits `feature_id <= 0` on observations | 0/50 (pass) | 2/58 (fails `negative_invalid_observation_feature_nonpositive`) | `m11.py` |
| observation observed_at < 0 check removed | validation omits `observed_at < 0` | 0/50 (pass) | 2/58 (fails `negative_invalid_observation_time_negative`) | `m12.py` |

The `before: 0/N` counts confirm each defect was unexercised before remediation; the
`after: 2/M` counts are the two repeat calls of the new case failing on the same violating
implementation. `validate_assignment.py q79` reports `MUTANT m9 CAUGHT` through `MUTANT m12 CAUGHT`
and `VALIDATED PASS`.
