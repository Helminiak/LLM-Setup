# Grader audit — independent of the authors

Run by the supervisor against every authored assignment, not by the authoring Codex instances. These are the
checks that decide whether a grader can be fooled rather than whether it agrees with its own reference.

## 1. Stub acceptance — can a candidate score without computing anything?

Three degenerate submissions were graded against all sixteen authored assignments:

| submission | what it is |
|---|---|
| `empty` | a fenced python block with a comment and no code |
| `stub_fn` | `solve`/`classify`/`reconstruct`/`assess` all returning `{}` |
| `no_fence` | fluent prose asserting a conclusion, with no fenced block |

**Result: 16/16 reject all three.** No assignment can be passed by writing confident commentary or by
declaring an API and returning an empty dict. This is the check that keeps the suite from rewarding prose,
which is the failure mode the owner warned about.

## 2. Blanket abstention — can a candidate score by refusing to decide?

Inference domains (Q03–Q08, Q10) correctly reward an explicit abstention when evidence is insufficient, which
creates an obvious exploit: abstain on everything. Every assignment was checked for at least one positive case
whose expected verdict is a substantive classification rather than an abstention.

**Result: 16/16 carry positive non-abstention cases** (q01 6, q02 2, q03 5, q04 2, q05 4, q06 3, q07 6,
q08 3, q09 2, q10 4, q11 4, q12 1, q13 5, q14 1, q15 8, q16 2). Blanket abstention fails everywhere. The
thinnest margins are q12 and q14 with a single positive case each; both are tasks where the positive case
carries several assertions, but they are the assignments most likely to be passed by a partially correct
implementation and should be watched in the model run.

## 3. Static arithmetic audit

All sixteen references and graders: **zero float literals, zero true division, no randomness**. Prices are
integer ticks, money integer cents, quantities integer contracts — the ES tick economics in `BASELINE.md`
cannot leak through a float.

## 4. What these checks do not establish

They do not establish that the grader is correct, only that it cannot be trivially fooled. Correctness is
established by independent solving — a different model deriving its own implementation from the specification
alone — and that is reported separately in `verification/RESULTS.md`.
