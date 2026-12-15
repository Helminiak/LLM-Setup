# OFEB-100 correction reconciliation — 2026-12-15 01:15 ET

Scope: existing OFEB-100 owner scope (issue #36 comment 7667150812, sha prefix `0369efbd01c338b9`,
read live 2026-12-15 01:08 ET and unchanged) plus the 2026-12-15 local-resource/conservation
directive. Baseline `LLM-Setup` `ofeb100/stage1` at `f8d0270`; frozen accepted subset `5e175d4`
(tree baseline `201d7d4`). No task was accepted by this analysis and no reference was changed by it.

## 1. Inventory at baseline (no hidden resets)

| item | value |
|---|---|
| authored task dirs | 99 (`q01`–`q100` except `q51`; its Kanban row is absent) |
| frozen accepted | 26, byte-identical to `201d7d4` (`FROZEN-SUBSET.json`) |
| preserved HOLD markers | 11: q01, q02, q03, q05, q06, q14, q17, q20, q21, q22, q41 |
| non-accepted cards with outstanding findings | 71 (63 latest first-line `RETURN_WITH_CORRECTION`, 8 latest audit `DEFECTIVE`) |
| outstanding findings | 343 |
| card run distribution (non-accepted) | 40 at 5 runs, 7 at 6, 16 at 3, 3 at 2, 3 at 16, 1 at 7, 1 at 10 |
| audit history | 58 tasks had ≥1 independent audit; 165 audit verdicts; 38 tasks have ≥2 `DEFECTIVE`; q01/q05/q41 have 15 each, q14 has 9 |
| reference hashes | all 6 sampled priority references pass their own suite; latest frozen accepted assets untouched |

All counts are generated from the Kanban `task_comments` DB, `~/.local/state/ofeb100/lifecycle/*.json`,
mechanical receipts and `git show f8d0270:...`. Evidence snapshot:
`~/.hermes/profiles/hermes-supervisor/cache/scratch/{reconcile-1214.json,review-diff-1214.json,outstanding-1214.json}`.

## 2. Reconcile corrections against original requirements and successive reviews

Classification method: for the latest recorded review per task, a finding is a **repeat** when its
normalised token-set similarity to a finding in an earlier review round is ≥ 0.45; otherwise it is
**newly surfaced**. A prior finding absent from the latest review is **resolved/closed by review**.
The threshold is a deterministic triage aid; the examples below were checked against the exact
finding text and task/spec revision.

| category | count / evidence |
|---|---|
| **Resolved by review** | 970 prior findings are absent from the latest review set. Examples: q52's earlier high-water/peak-equity gap, q46's `budget<0`/`enter<exit` gaps, q20's earlier per-lot clamp/signal-stop gaps, q44's earlier hardcoded-baseline gaps, q62/q64/q84's previous-round gaps are no longer in their latest lists. Concrete reference fixes: q44 baseline key now includes book (`9eeccf9`); q48 calendar-spread gross uses `forward_spread_ticks * 250` (`9eeccf9`); q72 rejects bool fee (`9eeccf9`); q76 rejects non-string leg/event kind (`9eeccf9`); q82 rejects bool `accepted` (`9eeccf9`); earlier q02 reference fix `ce51902`. |
| **Repeated after correction** | **18 of 343** outstanding findings repeat an earlier finding, on 10 tasks: q01 (2), q03 (1), q05 (1), q21 (6), q50 (1), q56 (2), q72 (1), q80 (2), q83 (1), q88 (1). Example q56: `skew_limit 0` with nonzero offset and empty-reports validation remained in the latest review at 23:27 after run 6; q72 numeric-field integer/boolean exclusion remained at 23:55; q83 short-to-long zero-crossing FIFO remained at 23:08. Earlier q01/q05/q41 audit series show the same recurrence pattern before the executed-probe rule. |
| **Newly surfaced (not demonstrated regression)** | **325 of 343** outstanding findings were absent from every earlier review. They name boundary branches, precedence pairs, per-leg/per-branch type checks and zero-crossing cases not previously exercised. No sampled finding shows a previously passing reference behaviour was changed to a wrong one; the q27 reference-contract discrepancy below is a source-verified contract violation, not a correction regression. |
| **Optional / documentation / prompt text** | 8 findings: q01 (provenance sections), q03 (provenance), q15 (candidate prompt missing Provenance/Boundaries), q17 (provenance/unit mismatch alongside behavioral gaps), q36 (spec must state two-key ordering), q72 (E04 provenance overclaim), q91 (spec must state calendar-spread notional economics), q97 (candidate prompt missing sections). They do not change graded arithmetic; campaign A1/process requires them, so they are non-behavioral documentation/process work rather than optional correctness defects. |
| **Unsupported by executed evidence** | None in the six independently reproduced priority findings (below). The first-line packages already record planned/assertion counts and RED/GREEN probes; we did not re-probe all 343. One outstanding finding is a substantive reference-contract discrepancy: **q27** claims `reference.py` drops a fill whose `order_id` was not added before a `REPLACE_REQUEST`; source inspection confirms `known.add(new_order_id)` at `reference.py:69-70` and the drop at line 78. That is source-verified, not yet executed as a probe, and is a reference defect candidate rather than a grader-coverage finding. |

### Answer to "why repeated rejection?"

1. **Insufficient coverage is the dominant cause** (≈335 of 343 outstanding findings are behavioral
   rule-falsifiability gaps). The campaign's own `ACCEPTANCE-STANDARD.md` §4 identifies the four
   recurring classes (precedence pair, sign/short/zero-crossing, branch-specific type/range,
   citation overreach); a mechanically VALIDATED suite still leaves sub-rules unfalsifiable.
2. **Worker execution** contributed repeats where a correction added a partial case but not the
   failure branch (q56/q72/q83 repeats above). Earlier cards q01/q05/q41 reached 15 audits each;
   frequency alone is not acceptance.
3. **Supervisor guidance/mechanics** had concrete faults: (a) `admit_corrective()` in the
   existing bridge refused seven cards (q28 q30 q39 q48 q49 q87 q91) that still had an authorized
   ordinary correction because a receipt timestamp was newer than the audit rejection, even though a
   current first-line review had returned corrections on that revision; fixed at 2026-12-15 01:11 ET
   to allow the bounded next run only when `first_line_state == "returned"` (existing suite 36/36
   PASS), and (b) the same bridge's `launch()` selected `latest_defects()` (the older audit list)
   before the current `lifecycle_findings()` when building the corrective prompt. The seven run-3
   launches therefore addressed the older audit list, not the newer first-line list. Fixed at 01:21
   ET to prefer current first-line findings when `first_line_state == "returned"` (compile OK, tests
   36/36 PASS); no rerun was started after the fix because those cards reached 3/3. (c) candidate
   prompts for q15/q97 lacked the required Provenance/Boundaries sections that spec.md carries. The
   earlier 5-run `codex_guided` record without a per-card `claude_joint` record remains disclosed as
   a process gap; no card got a run beyond its existing cap/authorization.
4. **Reference defects** are a small, evidenced subset: reference changes landed for q02 (`ce51902`),
   q04 (`a268608`), q21/q27/q28 (`412ab83`), q32/q38/q85 (`3b615da`), q34 (`79002db`), and
   q44/q48/q72/q76/q82 (`9eeccf9`). `ENGINEERING-VALUE.md` records q85's causal-oracle accusation
   resolved by executed mutants after `361ef78`; its 13 remaining findings are coverage. The latest
   outstanding reference discrepancy is q27 (source-verified above).
5. **Reviewer scope expansion** was not found in the sampled behavioral findings: the rules cited
   are in each task's spec or the campaign acceptance standard. The only non-behavioral requests are
   the 8 documentation/prompt/spec-text findings above; these are immaterial to reference
   correctness but required by the provenance/process standard.

## 3. Independent reproduction (existing grader/oracle, isolated copies)

Method: copied each task directory and the existing `ofeb_harness.py`/`protocol.py`/`ofeb_child.py`
into a temporary tree, ran the task's own grader via `validate_assignment.run_grader` on the
committed reference and on a minimal spec-violating mutation of its reference, and for five tasks
also executed the reference and mutant directly on a constructed witness input. No repo task file
was modified; no new grader/framework was added. Results in
`~/.hermes/profiles/hermes-supervisor/cache/scratch/reproduce-1214-results.json`.

| task | finding reproduced | reference | wrong mutant | witness / evidence |
|---|---|---|---|---|
| Q14 | Gap/time-violation latch fail-open: ignoring the `broken` latch after a gap passes the suite | 158/158 assertions PASS | **PASS 158/158** | gap then acceptable exhaustion row: ref `stage=0`, mutant `stage=1` (both `decision=unknown`) |
| Q15 | Snapshot selection uses input insertion order instead of greatest `seq` | 186/186 PASS | **PASS 186/186** | seq5 flat snapshot followed by seq3 short snapshot: ref `hold/flat`, mutant `amend_pair` for 2 contracts |
| Q20 | Execution qty integer guard only rejects bool in suite; accepting float passes | 240/240 PASS | **PASS 240/240** | mutated guard accepts float qty; violation of spec integer requirement |
| Q44 | Rule 1 lookahead deferred for complete-baseline, above-floor classes | 40/40 PASS | **PASS 40/40** | mutant only returns lookahead when missing/thin also applies; complete late-burst case unguarded |
| Q46 | `window == 1` treated as invalid passes suite; spec requires valid range 0 | 44/44 PASS | **PASS 44/44** | witness `window=1`: ref `status=ok`, mutant `status=invalid` |
| Q78 | `data_through_session != fit_session` instead of `>` passes suite | 112/112 PASS | **PASS 112/112** | witness `fit=5,data=3,decision=6`: ref `ok`, mutant `lookahead` |

Total: 6/6 material priority findings independently reproduced; **780 assertions current across
these six tasks pass a spec-violating implementation**. No sampled priority finding was refuted or
shown unsupported by executed evidence. q20's witness is the mutated guard itself (no constructed
input was needed to demonstrate acceptance of a non-integer qty); all other five have direct
reference/mutant witness differences.

## 4. Consequences and preserved boundaries

- Priority adaptive tasks Q14, Q15, Q20, Q44, Q46, Q78 have correct references but incomplete
  falsification suites; Q14/Q20 remain HOLD/parked, Q15/Q44/Q46/Q78 remain at their run limits with
  existing dispositions. No corrective run was authorized or consumed by this analysis.
- Seven already-authorized ordinary corrections (q28 q30 q39 q48 q49 q87 q91) were restored by the
  admission-gate fix; no counter was reset and no run beyond 3/3 was admitted. Run 3 executed and
  produced validated, receipted artifacts: q39/q49 committed `8d85b80`, q28/q30 `0c360fb`,
  q87/q91 `33b2332`. q48 run 3 also validated with a PASS receipt and no new artifact diff at
  3/3; q39/q49/q28/q30/q48 first-line reviews returned by 01:26 ET and q87/q91 first-line started
  01:26 ET. Because `launch()` used the older audit list in those prompts, the newer first-line
  findings remain for first-line review/HOLD rather than being claimed closed; the
  prompt-selection defect is fixed for future launches.
  A concurrent manual bridge invocation briefly overlapped reaping of q28/q30; their mechanical
  receipts were refreshed with the existing validator/`ofeb-receipt.py` path after the first-line
  review and match the committed artifacts (PASS, hash match true). No run counter changed.
- Existing references remain reusable DR100 candidates; see `DR100-ASSET-RECOVERY-1214.md`.
- Frozen accepted 26 unchanged; 11 HOLD dispositions and corrective histories preserved.
