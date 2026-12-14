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

## Batch 3 (q57, q59, q61, q63) — rejected, repaired, then ACCEPTED 4/4

First review: 0/4, but every defect was a case gap — "no wrong expected value, reference error or prompt defect".
Eleven passing wrong solutions across the four tasks, including six distinct rule violations on q61.

Repair: each worker received the reviewer's exact gap list and had to build the named wrong solution and show it rejected.
Additions only; references, alts, mutants and pre-existing expectations untouched.

```
q57  24 -> 25 cases    q59  12 -> 15    q61  19 -> 25    q63  18 -> 20
delta review at 8657073: ACCEPT q57, q59, q61, q63 — set ACCEPT
```

## Held: q83

The migration expanded 36 cases to 2194 (2160 permutation rows, 2.3 MB scenarios, 4388 assertions) and trimmed the
prompt's allowed imports to fit the harness. Exhaustive testing plus a task-contract change, both excluded by the
directive. Not adopted. Its warmup-vector observation is worth keeping: carry the warmup as ONE graded case and a few
discriminating orderings, not the full sweep.

## Deferred: q51

Entry signature `assess_portfolio(snapshot, request)` is two positional arguments; `ofeb_child.py` calls `fn(payload)`.
Not expressible in ofeb-grade/1 without redesigning the task API or changing the harness. Worker stopped and reported
rather than adapting the reference, which is the correct behaviour.

## Gate coverage caveat

`preacceptance_imports.py` reports 7 mismatches across 51 tasks — q03, q05, q06, q13, q15, q29, q30 — all of the form
"grader does not use run_cases". Those are legacy-grader tasks, so the imports gate is silent on them rather than passing
them. The claim "imports contract clean" is true only for tasks that grade through the shared harness.

## Authoring from scratch: q75 (stop versus stop-limit under a gap) — ACCEPTED at 4771611

First task in the campaign written end to end by a delegated worker. Authoring itself was correct on the first attempt
(VALIDATED PASS, 19 cases, 6 mutants, 5 own wrong solutions all rejected). It then took THREE independent review rounds,
and not one of them was about the code:

  round 1  the spec claimed the six mutants "show that the case set discriminates each declared rule". Seven rules had
           no mutant. A true task with a false description of its own coverage.
  round 2  the replacement text was transcribed from the reviewer's list without testing it, and two of the listed
           rules turned out to be caught by no case either. Same defect, one level up, in my own correction.
  round 3  two real cases added (sell limit exactly at the limit; accumulation across prints), coverage bullet now
           provably true, RECEIPT regenerated against the current spec hash.
  residual a sell-only first-print-limited solution still passed all 21 cases - the buy-side accumulation case did not
           constrain the sell side. Closed by one appended case at 22.

Lesson that generalises: a delegated author produces correct artifacts and unreliable claims about them, and a validator
cannot see the difference. The frontier reviewer's value is auditing CLAIMS. Every claim of the form "the cases cover X"
must be falsified by building the wrong solution and grading it against a reconstructed pre-change baseline: the gap is
closed only if that solution passes the baseline and fails exactly one new case.

Two further faults of mine that the same reviews caught: an uncommitted tool fix reviewed as if committed, and a summary
line that counted a skipped task as checked ("checked 5" after comparing one).

## q77 (conditionally independent signals) — eight review rounds, all of them about prose

Substance was settled by round 4: no ambiguous rule, no wrong expected value, six added cases each killing its intended
wrong implementation, imports contract clean, three invariants each caught. Rounds 5-8 refused on sentences only:

  5  "rules with no dedicated mutant are listed at the end of the mutant table" - stale cross-reference
  6  "one rule has no order-swapping mutant at all" - false, rule 4's precedence has none either
  7  "two rules rest on cases that no mutant fails" - false for rule 2, whose case m2 and m5 both fail
  8  "neither reverses the order ... no mutant tests the order itself" - false, m5 does reverse it

Three of those four were introduced BY ME while fixing the previous one, and round 8's wording came from the reviewer
itself and was still wrong about m5, which the reviewer then corrected.

Rule for authored specs, earned the hard way: never write a sentence that asserts an ABSENCE, a UNIQUENESS or an
EXHAUSTIVENESS about coverage. Write only what a table generated by running the mutants states, and when naming a rule
that rests on cases, name the cases that fail it - do not characterise what no mutant does, because that requires proving
a negative about thirteen files you did not write.

## q77 — ACCEPTED at 2ee254f

```
VERDICT:  ACCEPT q77 at 2ee254f
RESIDUAL: "every rule not represented in that list has a mutant" holds only by the spec's case-based
          definition, since no mutant directly breaks `excluded` sort order; the Provenance section's
          claims about external evidence were not checked.
```

Substance at acceptance: 36 cases, 13 mutants, three invariants each caught, imports contract clean (8 modules),
4 spec ambiguities none remaining, wrong solutions each killed by a named case, and a coverage section generated by
running the mutants rather than written from judgement.

Final state of the two authored tasks: q75 ACCEPTED at 4771611 (22 cases, 6 mutants), q77 ACCEPTED at 2ee254f.
Both were produced end to end by delegated DeepSeek workers at zero frontier authoring cost, and both were accepted only
after their claims were audited rather than their code.
