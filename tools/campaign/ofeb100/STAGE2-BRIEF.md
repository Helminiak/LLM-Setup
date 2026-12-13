# OFEB-100 Stage 2 — authoring contract (Q21–Q40)

Extends `STAGE1-BRIEF.md`. Everything there still applies. This file adds what Stage 1 taught us and what the
programme asks Stage 2 to cover. Where the two differ, this file governs.

## The domains, two distinct assignments each

| Domain | Assignments | Owner |
|---|---|---|
| quantitative research judgement | Q21, Q22 | MacBook Air |
| conflicting market evidence | Q23, Q24 | MacBook Air |
| statistical failure modes | Q25, Q26 | MacBook Air |
| complex execution scenarios | Q27, Q28 | MacBook Air |
| architectural reasoning | Q29, Q30 | MacBook Air |
| defective trading hypotheses | Q31, Q32 | 5090FE |
| capital and portfolio constraints | Q33, Q34 | 5090FE |
| data integrity at scale | Q35, Q36 | 5090FE |
| evidence sufficiency under uncertainty | Q37, Q38 | 5090FE |
| adversarial audit of a strategy artefact | Q39, Q40 | 5090FE |

The two assignments in a domain must be genuinely distinct problems — different inputs, different failure modes,
different correct answers. A second task that differs only in constants, thresholds or fixture namespaces is a
duplicate, not a second assignment. If you cannot make them distinct, say so rather than shipping a variant.

## What Stage 2 must test that Stage 1 did not

Stage 1 established that a model can reconstruct state and compute exactly. Stage 2 tests judgement:

- **Quantitative research judgement** — whether a model can distinguish a result that supports a conclusion from
  one that merely coexists with it; whether it reports uncertainty it actually has.
- **Conflicting market evidence** — evidence that points two ways, where a competent engineer must state what the
  conflict is rather than pick a side by preference.
- **Statistical failure modes** — overlapping windows, multiple testing, selection on held-out results, survivor
  bias, regime change, non-stationarity. The candidate must detect the defect in an analysis it is given.
- **Complex execution scenarios** — cancel/replace races, partial queue consumption across a price move, delayed
  acknowledgements, reconnect with in-flight orders, fills that arrive out of order.
- **Architectural reasoning** — given a stated constraint set, decide what must be isolated, where the
  authoritative state lives, and what the correct behaviour is when two components disagree.
- **Defective trading hypotheses** — a hypothesis stated as fact, with the evidence that would test it. The
  candidate must identify why the evidence does not establish it. Grading must not depend on whether the
  hypothesis is true; it depends on whether the candidate identifies the inferential defect.

## Strengthened requirements, from Stage 1's defects

These are mandatory in Stage 2 and are checked by the validator.

1. **At least two positive cases per assignment.** Not one. Stage 1's thinnest tasks (q12, q14) rested on a single
   positive case and were the assignments most likely to admit a partially correct implementation.
2. **An alternative valid implementation.** Ship `alt_correct.py`: a second, independently structured correct
   implementation. The grader must accept it. If your grader only accepts your own structure, it is grading style
   rather than the interface contract, and it will reject correct candidates.
3. **A Boundaries section in `spec.md`.** For every claim: `[EXCHANGE]`, `[VENDOR]`, `[OWNER]`, `[EMPIRICAL]`,
   `[HYPOTHESIS]`. Where behaviour is a synthetic stand-in for something we have not verified (Rithmic wire
   mapping, MDP tag layout, NinjaTrader lifecycle timing), say so explicitly and state that it is outside the
   scored interface.
4. **Every string value enumerated on every path**, success and failure, with precedence where two could apply.
   This single defect accounted for four Stage 1 rejections.
5. **Every distributional or interval output declares its encoding** — `[min, max]` pairs, ordered quantile lists
   with stated breakpoints, and what an empty observation set produces. This accounted for another three.
6. **No assertion on internal structure.** The grader calls the named API and inspects its return value. It must
   not inspect the candidate's source, module layout, helper names or intermediate variables.
7. **Risk-critical assignments** (Q33, Q34, Q37, Q38, Q39, Q40 unless you argue otherwise in `spec.md`) carry
   tagged invariants, each exercised by at least one case.

## Unchanged

`task.json` schema, the fenced artifact contract, grader exit-code contract, integer ticks and cents, causality
timestamps, evidence-sufficiency abstention, mutants, `cases.json`, the validator, one point per assignment.

## Self-validation before reporting an assignment complete

```
python3 tools/campaign/ofeb100/validate_assignment.py qXX
```

It must print VALIDATED, including `ALT PASS` for the alternative implementation. An assignment that does not
pass is not complete, whatever its prose says.

## Mandatory reuse-first baseline (supersedes any independent derivation)

`EVIDENCE-REGISTER.md` is binding. Before authoring an assignment you must:

1. Read the register entry for your domain and the artifacts it cites — at minimum
   `/home/joe/DR100/program/ttw/FLOW42-MATRIX.md`, the relevant functions in
   `/home/joe/DR100/program/ttw/engine/flow_engine.py`, and for statistical domains
   `/home/joe/DR100/program/ttw/engine/aggregate.py` and `label_outcomes.py`.
2. Put a `## Provenance` section in `spec.md` naming the register IDs the assignment builds on, what is reused
   directly, what is cited as a behavioural reference only, and what you are adding that the existing engineering
   does not do.
3. Where commercial detector behaviour (Flow42, TTW) is referenced, label it `[VENDOR]` or `[HYPOTHESIS]`. Commercial
   output is a behavioural reference, never mathematical ground truth. If it conflicts with our MBO evidence or an
   exchange rule, record the conflict rather than adopting either side silently.
4. Do not require anything our evidence cannot support. Examples that are now forbidden: requiring identification of
   true stop orders (MBO has no order-type flag), or implying an implementation of the Flow42 17-state auction
   classifier (our own matrix records it as not built).
5. Do not repeat a completed investigation. If you need new evidence, name the specific unresolved question first and
   mark the assignment BLOCKED rather than inventing an answer.

The five Stage 2 domains map onto evidence as follows: research judgement → E03, E04; conflicting evidence → E01,
E05; statistical failure modes → E03, E04 and the frozen-definitions gate; complex execution → E08, E10;
architectural reasoning → E02, E06, E10; defective hypotheses → the `[HYPOTHESIS]` items in E01 and E05; capital
constraints → E03 cost model; data integrity → E08; evidence sufficiency → E04 sample floors; adversarial audit →
E04 screens.

## Acceptance standard (binding, supersedes the checks below where stricter)

`ACCEPTANCE-STANDARD.md` governs. Its requirements that change authoring practice:

- **A3** — every declared invariant needs five classes: positive, negative, boundary, interaction, and an
  independently written mutation. The validator enforces at least two cases per invariant including a boundary case;
  the rest is verified by independent challenge.
- **A4** — age filtering applies to market observations only. Execution reports and emergency-control events are
  never discarded for age. Build the filter so this is true by construction.
- **A5** — capital-critical assignments must exercise long, short, partial fill, non-integral average entry, realised
  and unrealised P&L, costs charged once, a cancellation race, reconnect reconciliation and emergency recovery.
- **A6** — statistical assignments reuse `aggregate.py` / `label_outcomes.py` methodology: causal definitions fixed
  first, LOSO minimum at every stop, session-block bootstrap, BH correction, frozen definitions before validation
  data.
- **A1** — provenance alone is not behavioural equivalence: citing Flow42 or TTW behaviour requires an artefact.
- **A2** — no claim of superiority over a commercial reference without a quantitative comparison on the same events.
- **A8** — the 55 discovery / 74 holdout marker split is preserved; holdout markers are never consumed.
