# OFEB-100 review packets for Codex / Claude decisions — 2026-12-15 01:15 ET

Purpose: prepare compact, evidence-complete packets for outstanding frontier decisions while
reserving Codex/Claude subscription capacity for mandatory independent acceptance and genuinely
unresolved material technical defects. **No Codex or Claude call was made for these packets today.**
Source revision: `LLM-Setup` `ofeb100/stage1` `f8d0270`; frozen accepted `5e175d4`/`201d7d4`.

## PKT-0 — Mandatory independent acceptance queue: EMPTY (do not spend frontier)

- Board review column: 31 cards (`q50,q52,q54,q56,q58,q60,q62,q64,q66,q68,q70,q72,q74,q76,q78,
  q80,q82,q84,q86,q88,q90,q92,q94,q96,q98` + 6 HOLD cards with no first-line review).
- `admit_review(card, 'claude')` returns **admitted for 0 cards**: 25 review cards have a current
  first-line `RETURN_WITH_CORRECTION`; 6 (q01,q05,q06,q14,q17,q21) have `missing` first-line review
  and are on HOLD. Ready cards with current first-line returned: 34 more.
- No first-line `ACCEPT` exists on any card at this baseline. A frontier acceptance packet cannot be
  prepared without first-line acceptance and an exact-hash mechanical receipt; spending Codex/Claude
  here would violate SOP §5 and the owner's subscription-conservation instruction.
- Next admissible independent acceptance occurs only after a card's first-line review accepts the
  current artifact hash and `admit_review` passes; the packet must then bind the task tree hash,
  receipt hash, first-line package hash and exact findings closure.

## PKT-1 — Adaptive trade management: six bounded coverage decisions

For each card: reference is mechanically VALIDATED at the named revision; the listed finding was
independently reproduced by a spec-violating mutant that **passes the current suite** (isolated
copy, existing `validate_assignment.run_grader`; evidence `reproduce-1214-results.json`, 780 total
assertions accepted wrong implementations). Question for Codex/Claude: confirm whether each task
needs only bounded coverage-only correction (fixtures/mutants; reference frozen unless a substantive
defect is proven) or whether any rule text is genuinely ambiguous and requires a spec decision.
Preserve all run caps and HOLD dispositions until owner authorizes any run.

| card | revision | ref stats | current state | reproduced finding + executed witness | minimal completion scope |
|---|---|---|---|---|---|
| Q14 | latest `79002db`/`9eeccf9` snapshot; state `review` | 79 cases; reference sha `dfe08b2dd367…` | HOLD/parked; 9 audits; latest audit 3 findings | latch fail-open: 158/158 assertions PASS; witness gap then exhaustion row → ref stage 0 vs mutant stage 1 | add post-gap acceptable-row case + mutant `sequence/latch`; preserve 10 runs and HOLD |
| Q15 | `054967b`/`9eeccf9`; ready | 93 cases; sha `1c97bd25fe1e…` | run 5; first-line returned 6 findings | snapshot input-order selection: 186/186 PASS; witness seq5 flat vs seq3 short → ref hold/flat vs mutant amend_pair | add unordered-snapshot, flat-leaf, short exit-side, sub-watermark delta, clock-skew cases; fix prompt Provenance/Boundaries parity |
| Q20 | `3b615da`/`9eeccf9`; ready | 120 cases; sha `77073e362c51…` | run 6; first-line returned 11 findings | float execution qty accepted: 240/240 PASS (mutated integer guard) | add float/bool qty, branch-specific type/range, precedence pairs, heartbeat/second-stop, rejected-id reuse cases |
| Q44 | `9eeccf9`; ready | 20 cases; sha `dc4ba080f314…` | run 5; first-line returned 9 findings | lookahead skipped for complete classes: 40/40 PASS; complete late-burst unguarded | add complete-baseline/above-floor late burst, both-class floors/absences, per-book baseline values, unordered lists |
| Q46 | `9eeccf9`; ready | 22 cases; sha `545f78192708…` | run 5; first-line returned 2 findings | `window==1` rejected: 44/44 PASS; witness window=1 ref ok vs mutant invalid | add `window==1` valid range-0 case and `budget==0` with entries>0 |
| Q78 | `2799a12`; review | 56 cases; sha `96d073ac21d6…` | run 5; first-line returned 6 findings | `data_through != fit` passes: 112/112 PASS; witness fit5/data3/dec6 ref ok vs mutant lookahead | add data_through<fit, contamination/availability separation, count≥2, non-adjacent duplicate, non-first-row invalid cases |

All six are DR100 adaptive-risk/execution assets; reference arithmetic is not shown wrong by these
probes. Suggested technical disposition to review: one final coverage-only run **only if the owner
expressly authorizes it**; otherwise keep the references as reusable candidates with open grader
coverage findings. No counter reset, no automatic extension.

## PKT-2 — Genuinely unresolved material reference discrepancy: Q27

- Revision: `9eeccf9` task tree (15 cases; reference sha256 `a5b7d9bdd5fd…`).
- Spec line 36: “A fill is applied regardless of whether a request or acknowledgement has appeared.”
  Latest first-line finding (q27, current): `reference.py` and `grader.py` drop a fill whose
  `order_id` has not yet been added by an earlier `REPLACE_REQUEST`; task prompt says all chain order
  IDs are known. Source inspection confirms `known = {root}` and `known.add(new_order_id)` only at
  `REPLACE_REQUEST` (`reference.py:30,69-70`), then `if event["order_id"] not in known: continue`
  (`reference.py:78`).
- Decision requested from Codex/Claude technical review: does the spec require accepting a fill for
  any chain order ID before its `REPLACE_REQUEST`, and should the reference/grader be corrected
  (reference defect) with an executed discriminating fixture? This is the only outstanding finding
  source-verified as a reference/grader contract discrepancy; it is not a coverage-only card.
- Acceptance gate: any correction must show a RED probe (fill-before-request fails current suite or
  reference drops it), then reference/grader aligned to spec, validator PASS, independent review
  unchanged. Do not conceal by freezing incorrect code.

## PKT-3 — Local qualification completion (no frontier recommendation)

GSQ current candidate is now measured on all 26 frozen tasks under identical single-shot conditions:
13/26 (9/19 prior block + 4/7 completion block; artifacts: 12 at 8192/8192 with no fenced block,
including q07/q16 in the completion block; q23 mismatch 2/54). Basalt `qwen4-35b-a3b` remains 17/26.
The earlier `gsq-iq3s-262144` 2/7 block is not unioned. No raised-budget run is proposed without
specific owner authorization; the full evidence is in `QUALIFICATION.json` extension
`gsq-iq3s-candidate.completion_block`. Local model approval is not used for acceptance.

## Reserve rule

Frontier capacity is reserved for: (1) independent acceptance once a card becomes admissible; (2)
the Q27 reference-contract decision and any similarly proven material reference defect; (3) owner-
authorized escalation only. Routine coverage work remains with the existing economical worker lane.
