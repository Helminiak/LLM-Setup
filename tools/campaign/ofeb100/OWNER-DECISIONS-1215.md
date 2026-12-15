# OFEB-100 owner decisions, 39-card reconciliation, and reusable assets

Date: 2026-12-15. Authority: owner comment 7667150812 and the 2026-12-15 acceptance of the corrected-budget comparison. Scope: reconcile the 39 READY cards and the separately highlighted HOLD/review cards; no new qualification, no new infrastructure, no production change, no repeat investigation. Historical records and frozen task trees are unchanged.

## Accepted evidence preserved

- Corrected qualification: `QUALIFICATION-CORRECTED-1215.json` sha256 `77ee4e1f403482986d2d69b5309030b23c1be062a069320ab79f76a9a7d7a423`; report `.md`; executed driver sha256 `aa06235e972ae833f2c6690eda0ed1c9db9fed92a5563aa9760c7f176dd63f6a`; commit `7a4e8a8`.
- Historical `QUALIFICATION.json` sha256 `d82342bc7e853409adf1179148719129a3779512dc3b81ad8268de7f0a475540` unchanged; `FROZEN-SUBSET.json` sha256 `d48e845e64dfe4e92165720e8a200d5b22c33e4798c97f1ea8bf48ec95a19aca` unchanged.
- Protocol, wire verification (`wire_verification_all_ok=true`), qualification-time prompt adaptation, and both 26-task blocks are preserved exactly in those files. No production setting or guarded service was changed.

## Routing evidence updated from corrected paired outcomes

`ROUTING-CAPABILITY.json` and `routing.py` now use all 26 corrected paired outcomes, not the earlier 7-task block. Policy: prefer Basalt GPU0 for general engineering (22/26 vs GSQ 20/26; 231.09 vs 61.32 accepted/hour); use GSQ GPU1 for demonstrated complementary capability (q10 is the only GSQ-only pass) and as the concurrent independent alternative on the 19 both-pass tasks; q18/q71/q73 are GPU0-only; q12/q23 require delegation and q45 requires existing bounded escalation (DeepSeek-authored provenance exclusion) because neither local lane passed. `test_routing.py`: 12 passed.

## Retained budget lesson

The verified 2026-12-06/07 context-aware allocation lesson was retained in Hindsight (`OFEB-100 qualification allocation lesson and corrected routing evidence`) and in `BUDGET-CEILING-RECONCILIATION-1215.md` / `QUALIFICATION-CORRECTED-1215.md`: `max_tokens` is total generation including reasoning; use exact prompt tokenization + `RESERVE_ANSWER=8192` + `MAX_REASONING=24576` + `MAX_COMPLETION=None`, never a fixed 8192 or 16384 ceiling. The corrected run had completion >16384 on 11 GPU0 / 7 GPU1 tasks (max 28,070 / 27,856); budget-exhaustion signature is `finish_reason=length`, `completion_tokens==max_tokens`, empty content. The deferred production 65536 ceiling discrepancy is untouched.

## 39 READY-card reconciliation

Counts: parked protected HOLD: **4**; D1 adaptive cap 5/5: **3**; other capped 5/5 defer: **20**; D2 q27 reference cap 5/5: **1**; D3 stale-guidance cap 3/3: **7**; capped 6/6 prior authorization consumed: **4**. All 39 are currently denied autonomous dispatch by the existing bridge/admission rules; none is silently promoted.

| Task | Card | Runs | First-line | Findings | Parked | Valid escalation | Disposition |
|---|---|---:|---|---:|---|---|---|
| q02 | `t_9a62b8b9` | 5 | returned/RETURN_WITH_CORRECTION | 7 | yes | — | HOLD protected (parked); no run |
| q15 | `t_a00003c4` | 5 | returned/RETURN_WITH_CORRECTION | 3 | no | codex_guided ✓ | D1 — adaptive coverage-only run |
| q20 | `t_5901dced` | 6 | returned/RETURN_WITH_CORRECTION | 1 | yes | — | HOLD protected (parked, adaptive); optional explicit HOLD exception only |
| q22 | `t_82d5661d` | 5 | returned/RETURN_WITH_CORRECTION | 5 | yes | — | HOLD protected (parked); no run |
| q24 | `t_327d9e21` | 5 | returned/RETURN_WITH_CORRECTION | 1 | no | codex_guided ✓ | HOLD capped 5/5; defer; reference reusable |
| q25 | `t_ff64abcb` | 5 | returned/RETURN_WITH_CORRECTION | 5 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q26 | `t_590350d4` | 5 | returned/RETURN_WITH_CORRECTION | 3 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q27 | `t_5b9ec749` | 5 | returned/RETURN_WITH_CORRECTION | 7 | no | claude_joint ✓ | D2 — Q27 reference-contract correction run |
| q28 | `t_0faabf1b` | 3 | returned/RETURN_WITH_CORRECTION | 5 | no | — | D3 — stale-guidance corrective run (7-card bundle) |
| q29 | `t_cd569dff` | 5 | returned/RETURN_WITH_CORRECTION | 4 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q30 | `t_e3d53d18` | 3 | returned/RETURN_WITH_CORRECTION | 2 | no | — | D3 — stale-guidance corrective run (7-card bundle) |
| q31 | `t_6b95be5e` | 5 | returned/RETURN_WITH_CORRECTION | 3 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q32 | `t_bf7ac05e` | 5 | returned/RETURN_WITH_CORRECTION | 1 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q34 | `t_96648ae9` | 5 | returned/RETURN_WITH_CORRECTION | 2 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q35 | `t_a9a66300` | 5 | returned/RETURN_WITH_CORRECTION | 1 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q36 | `t_2da15256` | 5 | returned/RETURN_WITH_CORRECTION | 4 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q37 | `t_6a384a6b` | 5 | returned/RETURN_WITH_CORRECTION | 2 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q38 | `t_21e1aade` | 5 | returned/RETURN_WITH_CORRECTION | 5 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q39 | `t_34efddba` | 3 | returned/RETURN_WITH_CORRECTION | 5 | no | — | D3 — stale-guidance corrective run (7-card bundle) |
| q40 | `t_ff63e19f` | 5 | returned/RETURN_WITH_CORRECTION | 1 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q41 | `t_a74ff0e5` | 16 | missing/— | 2 | yes | — | HOLD protected (parked); no run |
| q42 | `t_a2f6cc64` | 5 | returned/RETURN_WITH_CORRECTION | 7 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q44 | `t_d9d0c741` | 5 | returned/RETURN_WITH_CORRECTION | 4 | no | codex_guided ✓ | D1 — adaptive coverage-only run |
| q46 | `t_ecec55e8` | 5 | returned/RETURN_WITH_CORRECTION | 2 | no | codex_guided ✓ | D1 — adaptive coverage-only run |
| q48 | `t_f521e2ca` | 3 | returned/RETURN_WITH_CORRECTION | 1 | no | — | D3 — stale-guidance corrective run (7-card bundle) |
| q49 | `t_f2999838` | 3 | returned/RETURN_WITH_CORRECTION | 1 | no | — | D3 — stale-guidance corrective run (7-card bundle) |
| q55 | `t_41d2b948` | 6 | returned/RETURN_WITH_CORRECTION | 5 | no | claude_joint ✓ | HOLD capped (prior authorization consumed); defer; reference reusable |
| q65 | `t_1747130f` | 6 | returned/RETURN_WITH_CORRECTION | 2 | no | claude_joint ✓ | HOLD capped (prior authorization consumed); defer; reference reusable |
| q67 | `t_f9a3f622` | 5 | returned/RETURN_WITH_CORRECTION | 3 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q79 | `t_1d0ce743` | 5 | returned/RETURN_WITH_CORRECTION | 1 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q81 | `t_c3c14ceb` | 5 | returned/RETURN_WITH_CORRECTION | 1 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q83 | `t_3cf0a8f2` | 6 | returned/RETURN_WITH_CORRECTION | 4 | no | claude_joint ✓ | HOLD capped (prior authorization consumed); defer; reference reusable |
| q85 | `t_c938fb6d` | 5 | returned/RETURN_WITH_CORRECTION | 1 | no | claude_joint ✓ | HOLD capped 5/5; defer; reference reusable |
| q87 | `t_58a040ed` | 3 | returned/RETURN_WITH_CORRECTION | 1 | no | — | D3 — stale-guidance corrective run (7-card bundle) |
| q91 | `t_96d1f475` | 3 | returned/RETURN_WITH_CORRECTION | 1 | no | — | D3 — stale-guidance corrective run (7-card bundle) |
| q93 | `t_79c1a993` | 6 | returned/RETURN_WITH_CORRECTION | 2 | no | codex_guided ✓ | HOLD capped (prior authorization consumed); defer; reference reusable |
| q95 | `t_1a1470ab` | 5 | returned/RETURN_WITH_CORRECTION | 1 | no | codex_guided ✓ | HOLD capped 5/5; defer; reference reusable |
| q97 | `t_ccadc6fd` | 5 | returned/RETURN_WITH_CORRECTION | 3 | no | codex_guided ✓ | HOLD capped 5/5; defer; reference reusable |
| q99 | `t_1b1ba69e` | 5 | returned/RETURN_WITH_CORRECTION | 5 | no | codex_guided ✓ | HOLD capped 5/5; defer; reference reusable |

Special non-READY cards included in the six reproduced defects:

| Task | Card | Column | Runs | First-line | Findings | Parked | Escalation | Disposition |
|---|---|---|---:|---|---:|---|---|---|
| q14 | `t_bcbe03a6` | review | 10 | missing | 3 | yes | — | HOLD protected (parked, adaptive); reuse reference; optional explicit HOLD exception only |
| q78 | `t_dfd61882` | review | 5 | returned | 6 | no | codex_guided ✓ | D1 — adaptive coverage-only run (attention: expires 2026-12-15T23:30:00) |

The other protected HOLD cards q01 q02 q03 q05 q06 q17 q21 q22 q41 and q20/q14 are unchanged; no parked marker was removed.

## Six reproduced adaptive-management coverage defects

Existing reproduction evidence (no new investigation): `scratch/reproduce-1214-results.json`; all six mutants pass the current suite with `reproduced: true`. References pass their suites; this is grader coverage, not wrong reference semantics (Q27 is the separate reference-contract exception below).

| Task | Card | Reproduced defect | Reference/mutant assertions | Current state | Minimal disposition |
|---|---|---|---|---|---|
| q14 | `t_bcbe03a6` | Gap/time-violation latch unexercised: fail-open mutant not freezing the chain after gap passes; witness `stage 0 vs 1` (decision unknown). | 158/158 | review, parked HOLD, 10 runs, 3 findings, no first-line review on record; no escalation | keep protected HOLD; reuse reference; optional HOLD exception |
| q15 | `t_a00003c4` | Eligible snapshot selection must use greatest sequence even when input order differs; witness `hold/flat` vs `amend_pair/qty 2` with gross 2500. | 186/186 | READY, 5/5, 3 findings; existing codex_guided escalation valid to 2026-12-15T18:04:18 | D1 coverage-only run |
| q20 | `t_5901dced` | Execution quantity integer check only rejects bool=True; mutant accepting float qty passes. | 240/240 | READY, parked HOLD, 6 runs, 1 finding; no escalation | keep protected HOLD; reuse reference; optional HOLD exception |
| q44 | `t_d9d0c741` | Rule 1 lookahead only tested on first burst; mutant ignoring late-burst lookahead passes. | 40/40 | READY, 5/5, 4 findings; existing codex_guided escalation valid to 2026-12-15T18:04:18 | D1 coverage-only run |
| q46 | `t_ecec55e8` | Rule 1 invalidates only window < 1; mutant treating window == 1 as invalid passes; witness `ok` vs `invalid`. | 44/44 | READY, 5/5, 2 findings; existing codex_guided escalation valid to 2026-12-15T18:04:18 | D1 coverage-only run |
| q78 | `t_dfd61882` | Spec line 28 treats data_through_session < fit_session as valid; mutant using != for contamination passes; witness `ok` vs `lookahead`. | 112/112 | review, 5/5, 6 findings; existing codex_guided escalation valid to 2026-12-15T23:30:00 | D1 coverage-only run |

## Q27 reference discrepancy (PKT-2)

Card `t_5b9ec749`, READY, 5/5 worker runs, 7 current first-line findings, existing `claude_joint` escalation valid to 2026-12-15T18:09:19. Source-verified in `CORRECTION-RECONCILIATION-1214.md`: `tasks/q27/reference.py` adds a replacement id to `known` then drops a fill with an unknown order_id, while the task prompt states all chain order IDs are known; `grader.py` has a separate `expected()` that must change with it. This is a reference-contract discrepancy, not a coverage-only finding. Do not silently edit spec or reference.

## Seven corrective executions affected by stale supervisor guidance

Cards `t_0faabf1b` q28, `t_e3d53d18` q30, `t_34efddba` q39, `t_f521e2ca` q48, `t_f2999838` q49, `t_58a040ed` q87, `t_96d1f475` q91. Each is at 3/3 with a returned current first-line review (current findings 5, 2, 5, 1, 1, 1, 1). Their most recent corrective was dispatched before the 01:21 ET fix and used the stale audit list; the current first-line findings were not the work order. None has a recorded escalation, so the bridge correctly denies run 4 until the SOP 5 prerequisite exists. No finding is discarded and no counter is reset.

## 24 other capped READY cards (deferred)

q02, q22, q41 are parked HOLD; q55, q65, q83, q93 are at 6/6 with their earlier owner authorization already consumed; the remaining 20 (q24, q25, q26, q29, q31, q32, q34, q35, q36, q37, q38, q40, q42, q67, q79, q81, q85, q95, q97, q99) are at 5/5 HOLD. Their references remain reusable engineering assets, but no further run is requested in the minimal package: the material bottleneck is coverage closure/independent acceptance, not another unpriced run.

## Minimum owner decisions to resume useful work

### D1 — Adaptive coverage closure (one run for Q15, Q44, Q46, Q78)
*Recommended and smallest.* Authorize one coverage-only corrective run for each of q15, q44, q46, q78 (`cases.json`, `fixtures/`, `mutants/` only; `reference.py` frozen unless a substantive reference defect is proven and separately approved; every added mutant must die on an added case via `ofeb-discriminate.py`; `validate_assignment.py` must PASS; independent audit still required). Existing codex_guided escalations satisfy the 4-run prerequisite; owner authorization is the remaining 5/5 gate. q15/q44/q46 escalations expire 18:04:18 and q78 at 23:30:00 on 2026-12-15, so refresh the recorded basis if action happens later. Q14 and Q20 remain protected HOLD and already provide reusable reference semantics; closing their suites is an optional explicit HOLD exception, not part of the minimum.

### D2 — Q27 reference contract (one bounded reference/grader correction run)
Authorize one bounded run for `t_5b9ec749` using its existing claude_joint escalation; allowed changes are `reference.py`, `grader.py` (keep its `expected()` in lockstep), `cases.json`, fixtures and mutants; require an executed RED probe showing the current reference drops the spec-required fill, then GREEN and validator PASS, with independent review unchanged. This resolves the only known reference-contract discrepancy; no new frontier call is required if the owner confirms the spec reading. If the intended semantic is ambiguous, authorize one bounded technical adjudication instead and leave the reference untouched until decided.

### D3 — Stale-guidance rework (one run each for Q28, Q30, Q39, Q48, Q49, Q87, Q91)
Authorize one bounded corrective run for each of the seven cards against the current returned first-line findings, and authorize the single escalation prerequisite needed at 3/3: one consolidated read-only Codex-guided escalation covering the group (recommended; one bounded frontier pass, not seven), or alternatively an explicit owner-authored escalation exception for the supervisor stale-guidance defect if zero frontier calls are preferred. The worker must use the current `lifecycle_findings()` work order, not the stale audit list; preserve reference and prior run history; acceptance remains independent.

No other additional authorization is requested. Owner acceptance of the corrected comparison (already given) plus D1/D2/D3 is the smallest set that produces material progress; everything else remains HOLD/capped or reusable reference material without changing protected HOLDs, frozen assets, grading requirements or production.

## Execution result update — 2026-12-15 05:00 ET

Owner granted the D1/D2/D3 exceptions and they were executed once each; see `AUTHORIZED-EXECUTIONS-1215.md` and `EXECUTION-PLAN-1215.md`. Findings counts in the readiness table above came from the older audit-defect list for some D3 cards; the pre-execution lifecycle findings counts were q28 8, q30 11, q39 4, q48 6, q49 4, q87 3, q91 4 (40 total), and those were the work order. Q78 was parked before execution because the mandatory Claude-collaboration prerequisite is absent. All executed cards produced VALIDATED PASS and receipt PASS; every first-line review returned further corrections, so no new assignment was accepted. All D1/D2/D3 single-use exceptions are consumed; q14/q20 protected HOLDs and all other exhausted cards remain untouched. No new authorization is requested in this update.
