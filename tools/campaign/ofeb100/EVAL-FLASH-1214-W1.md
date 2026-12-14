# Flash 1214 authoring evaluation — wave 1 (2026-12-14)

Operational check required by the owner's handover comment: the first eligible engineering
assignment on `deepseek/deepseek-v4.1-flash-1214` is used to evaluate it, and the result is kept
separate from the immutable 1017 qualification block.

## Assignment

Four Stage-3 benchmark tasks authored from scratch, one isolated task directory each, no
shared-file edits permitted, the repository's own `validate_assignment.py` as the only gate,
20-minute bound:

| task | domain | authored | validator |
|---|---|---|---|
| q42 | liquidity formation and withdrawal | yes | VALIDATED |
| q44 | order-flow toxicity | yes | VALIDATED |
| q46 | volatility and regime | yes | VALIDATED |
| q48 | spread and queue economics | yes | VALIDATED |

Measured: 4/4 first-pass VALIDATED, 194 s wall for all four in parallel, 61 API calls
(16 / 19 / 15 / 11), **zero frontier tokens** — the whole wave ran on the existing Nous
subscription route.

## Verification, performed by the supervisor against the artefacts, not the reports

- `validate_assignment.py q42 q44 q46 q48` re-run independently: VALIDATED on all four.
- Harness digest unchanged at `028c9e9a90708a85` — no worker edited the validator, the harness,
  the protocol or another task.
- `git status` showed only the four new task directories; no tracked file modified.
- Cases and mutants per task: q42 24 cases / 10 mutants, q44 15 / 12, q46 17 / 8, q48 14 / 5.
  Every mutant names the invariant it violates; each declared invariant is exercised.

## What this does and does not establish

It establishes that 1214 authors to the campaign's contract: it produced schema-correct
`ofeb-grade/1` tasks, integer-only arithmetic, out-of-process grading with a second-call check,
killed mutants, an independent alternative implementation and a provenance section, first pass,
with no frontier spend.

It does **not** establish benchmark quality. Mechanical validation cannot see a false claim about
coverage, and this campaign has already paid for that lesson three times (q75, q77, the q43/q45
imports defect). These four tasks are in `review` awaiting independent audit; acceptance is not
recorded here.

## Comparison with 1017 — deliberately refused

1017's number is 7/7 on a *frozen benchmark subset*, answering tasks. This is authoring tasks.
They are different jobs; a solve is not qualification for authoring, so no score comparison is
made and none should be read into this. 1017's first-attempt block in `QUALIFICATION.json`
remains untouched.
