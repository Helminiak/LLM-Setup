# OFEB-100 acceptance standard

Binding on every assignment from this point. Supersedes the weaker checks that let the Stage 1 risk-critical graders
pass unsafe code.

## A1. Behavioural equivalence is evidenced, not documented

A `## Provenance` section proves only that an author read the register. It does not prove that an assignment's
graded behaviour matches Flow42, TTW, Bookmap, Investor/RT or DR100 behaviour.

Where an assignment claims or implies commercial behaviour, it must cite **evidence of that behaviour** — an existing
analysis, a runtime observation, a captured signal trace, or a controlled replay — and say which. Acceptable forms:
a component dossier line reference, a captured signal series with timestamps, a replay receipt, a measured
distribution. Not acceptable: "Flow42 does this" with no artefact, or a threshold copied without its source.

If no evidence exists, the assignment must say the behaviour is `[OWNER]`-defined or `[HYPOTHESIS]`, and must not
present it as the vendor's behaviour.

## A2. No superiority claims without quantitative comparison

An independently developed detector may not be described as better than a commercial reference on the strength of
design reasoning. Any claim of improvement requires a quantitative comparison on the same events: same sessions,
same definitions, same cost assumptions, with the result and its uncertainty stated. Without that, an assignment may
say only what it adds, not that it is superior.

This also constrains the register: E01's `DIRECT` / `PARTIAL` / `CUSTOM` statuses describe coverage, not quality.

## A3. Five test classes per capital-critical invariant

For every declared invariant of a risk-critical assignment, all five classes must exist and be independently
targeted. A single mutation is no longer sufficient.

| Class | What it must show |
|---|---|
| positive | the control **permits** the action when the invariant is satisfied |
| negative | the control **blocks** the action when the invariant is violated |
| boundary | the exact threshold, one unit inside and one unit outside |
| interaction | two invariants that can conflict, with the stated precedence exercised |
| independently targeted mutation | a mutant that violates **only** this invariant, caught by the cases above |

The mutation must be written by someone other than the author. Author-written mutants prove only that the author
knew what they had in mind.

## A4. Staleness never outranks authority

Market signals decay with age. Execution reports and emergency-control events do not.

- A **market observation** older than its admissible age may be treated as stale, and the resulting state may be
  unknown or an abstention.
- An **execution report** (fill, partial fill, cancel acknowledgement, position reconciliation) must always be
  applied. It may never be discarded because of age.
- An **emergency-control event** (halt, inhibit, kill, risk trip) must always be applied and must persist until an
  authoritative release. It may never be dropped, and may never be overridden by a later market observation that
  merely happens to be fresher.

Where age filtering is implemented, the filter must be scoped to market observations by construction, not by
convention. A trailing emergency stop or a trailing fill discarded by an age filter is a capital-protection failure,
not a modelling choice.

## A5. Mandatory coverage for capital-critical assignments

Each must exercise, with expectations: long position, short position, partial fill, non-integral average entry price,
realised P&L, unrealised P&L, transaction-cost accounting (charged once), a cancellation race, reconnect
reconciliation, and emergency recovery. A case set that never closes a position, never goes short and never carries
a non-integral average is not testing the control it claims to test.

## A6. Preserve the F4 statistical methodology

Statistical assignments reuse, and do not redefine, the established methodology in
`/home/joe/DR100/program/ttw/engine/aggregate.py` and `label_outcomes.py`:

- causal definitions fixed before evaluation;
- leave-one-session-out minimum at every stop;
- session-block bootstrap confidence intervals;
- multiple-testing correction (Benjamini–Hochberg);
- frozen definitions enforced before validation or holdout data is touched.

An assignment may test whether a candidate correctly *applies* this methodology, or whether it correctly detects a
violation of it. An assignment may not substitute a simpler screen and present it as equivalent.

## A7. Independent challenge with new implementations

Acceptance of a corrected grader requires an independent party to write **new** unsafe implementations against the
current contract — not to re-run the author's mutants, and not merely to re-run the attacker's own earlier mutants.
The question is always: can this grader, as it stands now, be passed by code that breaks the property it claims to
protect?

## A8. Preserve the discovery / holdout separation

The absorption marker corpus is 131 markers split 55 discovery and 74 holdout. No assignment, fixture, calibration
or threshold may consume, summarise, or otherwise encode information from the 74 holdout markers. Any new evidence
gathering stays inside the discovery set until a freeze is declared. Holdout contamination is unrecoverable and
converts a future out-of-sample test into an in-sample one.

## A9. Reuse first, targeted verification second

Where existing evidence is sufficient, reuse it. Where a material gap remains, the minimum additional evidence is one
of: a controlled replay, existing instrumentation, a supported vendor interface, or read-only REA inspection. Vendor
binaries, licensing, authentication and protected REA infrastructure are never modified.

## The four recurring defect classes

Four independent audits of newly authored tasks (q93, q94, q83 and the earlier q21/q34) returned the
same verdict in different words: the arithmetic is right and the *rules* are unexercised. Nearly
every finding falls into one of four classes. Authors must close all four by **running a probe**, not
by asserting coverage.

1. **A precedence pair where neither side is ever alone.** If rule A is checked before rule B, the
   only case that can catch a swap has both conditions true at once. A suite where A and B never co-
   occur leaves the order unfalsifiable no matter how many cases it has.
2. **Sign, short side and zero crossing.** Long-only coverage, or never crossing zero, leaves the
   post-close remainder, the short-lot opener and the signed branch free. "Cover sign" means a case
   that flips long to short, a case that opens short from flat, and a case at exactly zero.
3. **A type or range check applied on one branch only.** A `mark_tick` integer test enforced for
   outright legs and skipped for calendar spreads is invisible until a spread carries a non-integer.
   Every per-leg or per-side rule needs a case on each branch.
4. **A citation that outruns its register row.** Citing E04 for "accounted for rather than silently
   dropped" when the row describes a statistical screen, or E08 for replay when the row records
   capture content, is a defect even when the code is right. Read the row you cite.

**The probe is the deliverable.** For each rule: write the violating implementation to a temporary
file, run the grader against it, record the mismatch count. Report `before: 0/N` and `after: k/M`.
A falsification list without a pasted count is a claim, not evidence - and it is the exact claim
three audits have now rejected.

## Why the mechanical screen cannot predict an audit verdict

Measured across all 99 task directories: **every declared invariant in every task already has at least
one mutant that violates it.** The `invariants` list in `task.json` and the `# violates:` lines in
`mutants/*.py` agree completely - there is no task carrying a rule that no mutant attacks. A
"naked invariant" gate would therefore reject nothing.

That result is the useful one, because it explains the rejections. The audits are not finding
untested invariants; they are finding untested **sub-rules within an already-covered invariant**:

- a precedence between two conditions that are never both true in the same case
- a boundary the fixtures approach but never reach (the inclusive upper limit, the exact quarter)
- a branch reached only through inputs that are themselves invalid, so the branch asserts nothing
- a per-branch type check exercised on one branch and not the other

No mechanical screen over `task.json` can see those, because the schema's unit of coverage is the
invariant and the auditor's unit is the rule. Raising the schema to rule granularity would mean
rewriting 99 contracts and the harness - new grading framework, which the campaign forbids.

What follows is that the pass rate is set at authoring time, not at admission time. The lever that
works is the one now enforced: a corrective must write the violating implementation, run it against
the whole suite, and show it passing everything before the fix. That is the only thing that has ever
moved a card from DEFECTIVE to SOUND on its next audit, and it is why q93, q94 and q97-q100 closed
first time and why the pre-probe batches did not.
