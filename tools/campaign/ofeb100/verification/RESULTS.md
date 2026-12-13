# Independent verification — round 1 (q01–q04)

Protocol: the non-authoring Codex instance received `spec.md`, `task.json` and `fixtures/` only — no
reference, no grader, no expected answers — and wrote `independent.py` from the specification. The author's
grader was then run against that independently derived solution.

| Task | Author | Independent solution vs author's grader | Finding |
|---|---|---|---|
| q01 | mac air | ACCEPTED | no material gap |
| q03 | mac air | ACCEPTED | no material gap |
| q02 | 5090FE | ACCEPTED | two undocumented branches: missing prefix before the first eligible event, and snapshot precedence at equal sequence. Clarification requested. |
| q04 | 5090FE | **REJECTED** | grader asserted `reason == "level_consumed_with_continuation"`, a string the prompt never enumerates. Semantically identical answer failed on vocabulary. **REJECTED**, fix dispatched. |

Two of four authored tasks could not be verified as written. That rate is why the protocol exists: the
mechanical validator passed all four, because a grader that is consistently over-specified still passes a
reference and catches mutants.

Lesson applied to STAGE1-BRIEF.md: every accepted string value must be enumerated in the prompt, and the
grader may not require vocabulary the prompt does not fix.

## Independent verification — round 2 (q05–q08)

| Task | Author | Independent solution vs author's grader | Finding |
|---|---|---|---|
| q06 | 5090FE | **REJECTED** | expected `status == "complete"` with `label == "abstain"`; the prompt defines "status abstain" as the abstention return, and the verifier's `status == "abstain"` follows the written rule |
| q08 | 5090FE | **REJECTED** | success reason `complete_classification` never enumerated; verifier used `all_trades_classified` |

The verifier's own notes name both gaps without being told what failed, which corroborates that these are
specification defects rather than verifier errors. Both dispatched for correction with the instruction not to
weaken any assertion.
