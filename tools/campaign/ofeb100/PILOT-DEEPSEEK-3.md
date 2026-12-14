# DeepSeek authoring pilot — three Stage-2 assignments

Delegated DeepSeek Flash 1017 workers, three isolated workspaces, existing validator as the only gate.
The pilot's criterion is mechanical validation **and** independent acceptance — mechanical PASS alone is not acceptance.

## Assignments and starting defects

| task | defect it was sent to fix | entry | assertions |
|---|---|---|---|
| q43 | `check.cmd` pointed at `/private/tmp/ofeb100/...`, a macOS path that cannot resolve here | `assess_markouts` | 20 |
| q45 | no `ofeb-grade/1` protocol declared | `assess` | 16 |
| q47 | no `ofeb-grade/1` protocol; `cmd` used a `${OFEB100_ROOT:-…}` form the protocol rejects | `queue_economics` | 20 |

Baseline for all three before the pilot: `VALIDATED FAIL`.

## Result

`VALIDATED PASS` on all three — 14/14, 12/12 and 15/15 checks, re-run by the supervisor in each workspace.
Cost: 46 API calls, 166 s wall across three parallel workers, **zero frontier tokens**.

## Verification, performed against the pre-migration originals

| property | q43 | q45 | q47 |
|---|---|---|---|
| `reference.py` byte-identical | yes | yes | yes |
| every mutant byte-identical | yes | yes | yes |
| `cases.json` expected values unchanged | yes (structural move only) | yes (additive `scenario` key) | yes (file unchanged) |
| harness files unmodified in the workspace | yes | yes | yes |

Each worker was barred from changing any expected value or reference behaviour and was told to stop and report rather than
edit an expectation that disagreed. None disagreed.

## Authorship exclusion

q43, q45 and q47 are excluded from DeepSeek's qualification set permanently. A model is never scored on a task it helped
author. Its 7/7 on the frozen subset is unaffected: it authored none of q07–q23.

## Acceptance

## Acceptance

Independent review of `91b8a45` **rejected q45 and q47**: both graders passed `imports=[]` while their prompts promised
stdlib modules, so a model following the prompt would have been scored as a dependency failure. The oracle was intact;
the tasks were unfair. Fixed in `ea82aed` and re-reviewed.

Delta review verdict at `ea82aed`: **ACCEPT q43, ACCEPT q45, ACCEPT q47 — set ACCEPT.**

Prevention: `tools/campaign/ofeb100/preacceptance_imports.py` compares every prompt's declared module list with its
grader's imports before a task can reach a reviewer.

The pilot criterion is met: 3/3 mechanical and 3/3 independent acceptance, at a cost of one batched acceptance review and
one delta review — no frontier authoring.

## Batch 2 (q49, q51, q53, q55) — one accepted, one discarded, two rejected

```
q53  ACCEPT by independent review (one narrow loss noted: detection of a contrived forecast store now depends on case order)
q51  DISCARDED by the supervisor before review — worker rewrote reference, alt, three mutants and three expected values
q49  REJECTED by review: prompt/spec still claim "independent requests, only the second scored" while the harness
     sends the same request twice; and a solution ignoring `revision` now passes where the legacy grader rejected it
q55  REJECTED by review: two inline hidden vectors from the legacy grader were not carried over, and three wrong
     solutions now pass (sorted by event_id only, no sorting, conflict-only-if-side-differs)
```

Commit `422b37b`. The lesson moved from under-checking (batch 1: imports) to over-reaching (batch 2: rewriting frozen
content) and to silent coverage loss (batch 2: checks that lived inside a grader are not a specification).

Repair pass dispatched under tight grants, gated by the reviewer's own probe scripts: an ignored-revision candidate must
be rejected on q49, and the three wrong-solution candidates must be rejected on q55. A grader that passes is not the test;
a wrong answer that fails is.
