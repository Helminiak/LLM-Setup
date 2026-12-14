# Admission enforcement — implementation and executed evidence

Enforcement lives in the executor bridge that already runs the campaign tick. There is no second
dispatcher: `ofeb100_bridge.py` imports `ofeb_admission.py` from its own directory and calls one gate
immediately before it claims a card for rework or hands one to a reviewer. A denied admission does not
raise, does not retry and does not fall through to another lane — the card stays where it is and the
reason is recorded on it.

## Implementation revision (sha256)

| file | sha256 |
|---|---|
| `~/.hermes/profiles/hermes-supervisor/scripts/ofeb100_bridge.py` | `c86afe4b0fb406ede78b3ba69a800ed72f6f60307aa0444f1b01e69ee5183578` |
| `~/.hermes/profiles/hermes-supervisor/scripts/ofeb_admission.py` | `c877a3ca0cf68fba55e1b718f902fb283f73c9ca8d6b97373d3263b6318206b2` |
| `~/.hermes/profiles/hermes-supervisor/scripts/ofeb-receipt.py` | `55abbd2a2f11cb95fb3dc237f2922d883f8f1601221ee8131933da50e275d411` |
| `~/.hermes/profiles/hermes-supervisor/scripts/test_ofeb_admission.py` | `5fb61e516acccc28a850bab5dedd5d39027ce2043dd5bcceddefd513886bffa8` |

Harness digest at the time of writing: `028c9e9a90708a85`.

## What each gate enforces, and on what evidence

Review admission (`admit_review`) refuses unless all of the following hold. Every input is recomputed
locally; none of it is a worker's claim about itself.

1. a mechanical receipt exists with `verdict: PASS`
2. the receipt's `harness_sha` equals the digest recomputed from the four harness files
3. the receipt carries `artifact_sha` for the task directory and it equals the hashes recomputed now
4. the receipt is newer than the newest DEFECTIVE verdict
5. every outstanding finding of the newest audit verdict has a probe record whose `before` shows the
   violating implementation passing everything, whose `after` shows it failing, and whose mutant is in
   the validator's own CAUGHT list
6. the probe failure signal is behavioural (`case_mismatch`, `assertion`, `output_mismatch`); an
   `import_error`, `execution_error`, `timeout`, `exception` or `crash` is refused because it says the
   probe was never run, not that the rule was tested
7. the reviewer host is not `authored_by_host`
8. the rejection count, counted from the audit comments rather than the card, does not exceed the
   corrective limit without a recorded escalation basis

Rework admission (`admit_rework`) refuses a frontier host (Codex, Claude) unless a valid, unexpired
escalation basis is recorded for that card; routine correction is admitted on the DeepSeek lane.

`ofeb-receipt.py` builds the receipt from the validator's own output — it runs the validator, parses
`MUTANT <name> CAUGHT`, recomputes the artifact hashes, and writes `PASS` only if every probe checks
out. A probe that does not discriminate or a mutant the validator did not catch produces a `FAIL`
receipt with the reasons listed.

## Executed evidence

### Deterministic suite — 22 passed, 0 failed

```
== negative: review must be refused ==
no receipt at all                              PASS
stale harness digest                           PASS
no artifact hashes                             PASS
artifacts changed after receipt                PASS
unchanged since rejection                      PASS
probe failed by import error                   PASS
probe passes before the fix                    PASS
probe mutant not caught                        PASS
probe does not cover finding                   PASS
reviewer authored the correction               PASS
beyond corrective limit, no escalation         PASS
== positive: review must be admitted ==
valid receipt                                  PASS
other lane reviews deepseek work               PASS
migration with nothing outstanding, no probes  PASS
== negative: frontier rework must be refused ==
codex rework without escalation                PASS
  denial names the escalation basis            PASS
codex rework beyond limit                      PASS
== positive: escalation and routine lane ==
codex rework with recorded basis               PASS
routine lane admits deepseek                   PASS
expired basis refuses frontier rework          PASS
== citation closures ==
citation finding closed by register quote      PASS
citation quote not in the register             PASS
```

A finding that is a citation claim has no behaviour to falsify. It is closed by quoting the register
line that decides it, and that quote is checked verbatim against `EVIDENCE-REGISTER.md` when the card
is admitted - so a documentation closure is a claim about the source, not prose about itself. A
closure may name another `source` file (q36 cites the literal in its own `spec.md`), and the quote is
checked against that file instead.

The positive controls are deliberate: a gate that refused everything would pass every negative case
and stop the campaign silently.

### Live proof 1 — attempted unauthorised Codex rework, denied before invocation

Authoring lane forced on against the real board and a real rejected card:

```
REWORK DENIED t_58a040ed on 5090fe: frontier rework on 5090fe requires a recorded escalation
basis; routine correction routes to DeepSeek 1214
```

No packet was created and no Codex process was started for that card — the gate runs before `claim`
and before `launch`, so there is nothing to invoke.

### Live proof 2 — review dispatch lacking current evidence, denied

```
REVIEW DENIED t_bcbe03a6 on 5090fe: receipt carries no artifact hashes - evidence is not bound to this revision
REVIEW DENIED t_c00d9657 on 5090fe: receipt carries no artifact hashes - evidence is not bound to this revision
REVIEW DENIED t_9a62b8b9 on 5090fe: receipt carries no artifact hashes - evidence is not bound to this revision
REVIEW DENIED t_30b262ad on 5090fe: receipt carries no artifact hashes - evidence is not bound to this revision
```

### End to end — a card that now passes on real evidence

q04 after its third corrective: validator `VALIDATED`, 13 mutants caught, receipt `PASS` with 9
probes each `0/N -> k/M` and artifact hashes bound; `admit_review(t_3f7f70ef, '5090fe')` returns
`(True, 'admitted')`. The same gate refused one of its own probes (m12, `1/5 -> 2/21`) because a
probe that already failed before the fix does not discriminate; it was removed rather than recorded as
evidence it is not.

## Correction to the record

The earlier count of "133 defective audits" in the status report is the count of audit verdicts that
returned DEFECTIVE across the day's comment history, including re-audits of the same card. It is
measured, not estimated, but it is a count of verdicts rather than of distinct tasks: 52 distinct
tasks were audited. Both numbers are in `ofeb-metrics.py`.

## SOP §5 lifecycle enforcement (2026-12-14 17:30)

Pinned source: `Helminiak/dr100-engineering-control` `docs/sop/engineering-operations.md` §5,
sha256 `41d18d142451baad4a9ad8c5c7b2d830f6827f3c60fd313e503370d5452ba786` (verified checkout
`/home/joe/Downloads/dr100-engineering-control`; the GitHub raw path the instruction named returns 404,
so the SOP was read from the verified local checkout and its digest recorded here).

What §5 requires and what now enforces it:

| §5 rule | Enforcement |
|---|---|
| Three worker runs per card, five across linked continuations, never reset | `ofeb_admission.lifecycle` records every run; `worker_run_count` gates `admit_corrective`. Runs 4 and 5 need a supervisor-recorded escalation with `stage` of `codex_guided` or `claude_joint`; run 6 is refused as a HOLD |
| A review is not a worker run | first-line and frontier reviews are recorded under `reviews`, never under `worker_runs` |
| Cheap model diagnoses before frontier acceptance | `admit_review` refuses any card without an accepting `first_line` review bound to the current artifact hash |
| Two evidence-based corrections, each with a changed hypothesis | the corrective prompt opens with the audit findings verbatim and the probe-first method; a run that changes no artifact is not re-admitted |
| No repeat review of unchanged artifacts | existing `corrected_since_rejection` + `verdict_is_fresh` |
| A launch that never woke up is not a worker run | `void_worker_run` marks it, with the evidence, instead of charging the card |

Executed evidence, 36/36 deterministic tests (`test_ofeb_admission.py`), including the negatives that
matter: no first-line review → refused; first-line bound to an older revision → refused; first-line
returned corrections → refused; fourth run without a supervisor decision → refused; Codex-guided run on
a recorded decision → admitted; sixth run → HOLD.

Reconciliation of the existing backlog against real histories (`state/lifecycle-reconciled.json`):
worker runs = 1 initial + one correction per audit rejection, taken from the audit record because a
commit is not a run and this campaign never recorded runs directly. Distribution over 99 cards:
26 accepted, 28 at run 2, 13 at run 3, 21 at run 4 (Codex-guided stage), 1 at run 5, 10 at or past the
cap and therefore HOLD.

### Autonomous corrective execution, demonstrated (17:23)

The gap was that a rejected audit could not start its own rework: the bridge audited and the supervisor
corrected. The bridge now runs two more lanes off the same five-minute wake, through the same `launch()`
that ships a packet to a Codex host, on the same DeepSeek model the supervisor delegates to:

- **first-line review** - a card with a receipt but no accepting first-line review at its current artifact
  hash is reviewed by DeepSeek Flash 1214, which writes a correction package bound to a hash the
  supervisor computes itself
- **corrective** - a card with outstanding findings, under the run cap, not parked and not already in
  flight gets one bounded worker turn whose prompt carries the findings verbatim and the probe-first
  method

Both are gated by `admit_corrective` / `admit_review`; neither can be started for a parked card, a card
at the cap, a card whose artifacts already changed, or an unchanged rejected revision.

Executed end to end, no owner message: **q46**, worker run 3 of 3, closed five findings with five
mutants (negative budget, inverted band, unknown-leg and invalid-before-warmup precedence, short-tape
warmup), 17 -> 22 cases, `PROBES.json` and `CITATIONS.json` written, `VALIDATED`, receipt **PASS with 13
mutants and 5 probes**. Commit `bbb6b5e`.

Implementation digests at this revision:

| file | sha256 |
|---|---|
| `ofeb100_bridge.py` | `ab65ffc1b9ec99c8...` |
| `ofeb_admission.py` | `b1832b9bc375621b...` |
| `test_ofeb_admission.py` | `f2e6cb8a3b6d6435...` |
| `ofeb-discriminate.py` | `a7f440b7ed94c79b...` |

`ofeb-discriminate.py` verifies a probe claim by execution rather than by trust: it reconstructs the
suite as it stood at the last rejection from git, runs the mutant against it and requires zero failures,
then requires a case mismatch against the corrected suite. Applied to the representative five - q02,
q03, q15, q28, q87 - every probe discriminated: the wrong implementation passed the pre-correction
suite and failed the corrected one on a named case.

### The representative five, verified by execution (17:40)

`ofeb-discriminate.py` was run against five corrected assignments chosen to span the defect shapes the
audits keep finding. Every probe passed the test the SOP actually requires: the deliberately wrong
implementation was accepted by the suite as it stood at the last rejection, and rejected by the corrected
suite on a named case with a `mismatch`.

| task | shape | probes | result |
|---|---|---|---|
| q02 | reference vs spec contradiction | 6 | all discriminate |
| q03 | a fixture that could not fail | 4 | all discriminate |
| q15 | branch that never reached the rule | 3 | all discriminate |
| q28 | exact-rational boundary (604/3) | 4 | all discriminate |
| q87 | baseline-order independence | 1 | all discriminate |

**Three of five was the bar; five of five cleared it**, so the method expands to the rest of the backlog.

One defect in the tool surfaced here and was fixed rather than worked around: q15 edited a fixture as
part of its correction, and the first version of the checker only pruned extra fixtures, so it validated
the correction against its own edited content. Fixtures are now restored from git at the baseline
revision before the before-run, which is the only version of the check that proves anything.

### Two lane defects found by running it (17:50)

**A returned first-line review was re-dispatched as a review.** The lane asked "is the current revision
accepted", which is false both when no review exists and when the reviewer sent the artifact back, so a
card whose reviewer had already returned 18 corrections went straight back to the reviewer. That is the
repeat-review-on-unchanged-artifact defect the campaign has already paid for twice. `first_line_state`
now returns `missing`, `stale`, `returned` or `accepted`, and the lane dispatches only on the first two;
`returned` is work for the worker.

**A card the reviewer returned was not a corrective candidate.** The corrective lane scanned only `ready`,
and a first-line-returned card sits in `review`, so the corrections were filed to nobody. Candidates now
include review-column cards carrying either an audit finding or a returned review.

Both were found by watching the lane work rather than by reading it, which is the only way this class of
defect shows up.
