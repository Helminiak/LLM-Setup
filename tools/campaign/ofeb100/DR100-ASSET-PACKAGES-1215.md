# DR100 reusable asset packages and independent assignment packets (2026-12-15)

Authority: OFEB-100 owner comment 7667150812 and 2026-12-15 acceptance of the corrected-budget comparison. This converts already-recorded engineering evidence into reusable reference assets and dispatch-ready assignment packets; it performs no new benchmark, changes no task tree, and does not accept any card by argument.

Machine-readable inventory: `DR100-REUSABLE-ASSETS-1215.json` (41 referenced references: 26 frozen-accepted + 6 adaptive candidates + 8 safety/accounting candidates + 1 execution/recovery candidate, q27 coverage-open). Every entry records current `reference.py` sha256, entry points, cases count, task directory and status. `source_commit` is `7a4e8a8266e95ec91ddd7e5d5122d6c00e3159e9`.

## Reusable asset packages

### Package A — Frozen-accepted reference library (26 tasks)

Tasks in `FROZEN-SUBSET.json` (`tree_sha256` and independent acceptance preserved; sha256 of FROZEN-SUBSET `d48e845e…`). These have recorded VALIDATED status and frozen task trees. Reuse them for executable semantics, fixtures and regression testing; do not mutate their frozen trees. `QUALIFICATION-CORRECTED-1215.json` now provides paired Basalt/GSQ outcomes for these 26; `ROUTING-CAPABILITY.json` is the routing evidence.

### Package B — Adaptive trade-management references (6; coverage open, references mechanically correct)

Source: `reproduce-1214-results.json` (six reproduced `reproduced: true` witnesses), `CORRECTION-RECONCILIATION-1214.md`, `REVIEW-PACKETS-1214.md`. These are executable reference semantics for DR100's adaptive-management layer, but their current test suites do not kill a falsifiable mutant until the named coverage run closes. Safe reuse now: reference semantics, invariants, fixtures and consumer-side contract tests. Not yet safe as a trusted benchmark score or sole oracle.

| Task | Entry point(s) | Cases | Reference sha256 (16) | Capability | Open reproduced defect | Local disposition |
|---|---|---:|---|---|---|---|
| q14 | `assess` | 79 | `dfe08b2dd3677360` | thesis invalidation: freeze after gap/time violation | gap latch fail-open mutant passes | protected HOLD; reuse reference; optional HOLD exception |
| q15 | `reconstruct,result,reconciled,stress_risk,manage` | 93 | `1c97bd25fe1edafc` | eligible snapshot selected by greatest sequence independent of input order | input-order mutant passes | D1 coverage-only run |
| q20 | `solve` | 120 | `77073e362c51c958` | execution containment: integer quantity validation | float qty mutant passes | protected HOLD; reuse reference; optional HOLD exception |
| q44 | `_trunc,discriminate` | 20 | `dc4ba080f31420cd` | pair adjustment: rule 1 lookahead in later bursts | late-burst mutant passes | D1 coverage-only run |
| q46 | `classify` | 22 | `545f78192708a5e1` | regime/window boundary (`window==1` invalid) | window==1 mutant passes | D1 coverage-only run |
| q78 | `_blank,_decay,decay_signal` | 56 | `96d073ac21d6eb1d` | signal decay/re-estimation lookahead guard | `!=` contamination mutant passes | D1 coverage-only run (review column) |

### Package C — Safety, accounting, execution references (8; coverage open, references mechanically correct)

Source: `ENGINEERING-VALUE.md` (§§3–4) at its recorded validation point; task trees were not modified by this change and validation was not rerun. Safe reuse: executable semantics and fixtures; label the suite as coverage-open and do not claim independent acceptance.

| Task | Capability | Local state / disposition |
|---|---|---|
| q84 | fail-safe when authoritative state is unknown | earlier owner authorization consumed; HOLD; reuse reference |
| q94 | recovery must not double count | earlier owner authorization consumed; HOLD; reuse reference |
| q55 | out-of-order and duplicated exchange records | 6/6 HOLD; reuse reference |
| q56 | session boundary and clock skew | review column, capped/HOLD path; reuse reference; no new authorization requested |
| q93 | two components disagreeing about position | earlier authorization consumed; HOLD; reuse reference |
| q52 | drawdown control not overridable by signal | HOLD; reuse reference |
| q83 | emergency control surviving any ordering | earlier authorization consumed; HOLD; reuse reference |
| q65 | kill-switch semantics and release authority | 6/6 HOLD; reuse reference |

Exact entry points, hashes and case counts are in `DR100-REUSABLE-ASSETS-1215.json`.

### Package D — Q27 corrected reference (coverage open)

`tasks/q27/reference.py` (`reconcile_cancel_replace`, 25 cases, sha256 `0534ac25c30104fbc698f7faecb66e02cde6078639ffc5261f1a67ff28708d75`; grader sha256 `b965729d480fa2a7e49fbd2a94e77e89d11fff3c25c48889ed0fba8991c9e235`; cases sha256 `18d9cf85b1b848577b4b087f2d6d060ae044b659491e2099bceb0d3fea3684eb`) has the D2 contract correction (`ae1cee9`): reference and grader `expected()` in lockstep honor the prompt guarantee that every chain order ID is known, so a fill before `REPLACE_REQUEST` or before a secondary `SUBMIT` applies. The earlier `a5b7d9bd…` hash and the "reference-contract-open" label are stale and must not be used.

The latest coverage-only execution (`fc401ef8266d8232bd5a5960463db6464c8dc3de`, 25 cases / 25 mutants, validator+receipt PASS) and first-line review (`/home/joe/.local/state/ofeb100/firstline/t_5b9ec749.json`, `RETURN_WITH_CORRECTION`) leave six coverage findings: realized-loss sign, `filled > target` plus active `CANCEL_ACK` precedence, short-to-flat average reset, short-to-long flip average, fill before secondary `SUBMIT`, and old `CANCEL_ACK` before `REPLACE_REQUEST` with no ack. Q27 therefore remains **reusable executable reference semantics, coverage-open, not independently accepted and not production-qualified**; do not present it as a trusted sole cancel-replace oracle. All prior evidence and frozen task history are preserved.

## Independently acceptable assignment packets (historical; OFEB parked)

**All packets below are historical records. The 2026-12-15 owner STOP directive parks OFEB-100; no packet below is active or authorized.**

These are scoped dispatch packets; escalation prerequisites and independent acceptance are preserved. Full rationale and current card IDs are in `OWNER-DECISIONS-1215.md`.

### Packet D1 — coverage-only adaptive runs (q15, q44, q46, q78)

- **Owner decision required:** one per-card authorization file for one bounded correction run each (q15/q44/q46/q78 sit at 5/5; existing valid codex_guided escalations remain the 4-run prerequisite; expiry 2026-12-15T18:04:18 for q15/q44/q46, 2026-12-15T23:30:00 for q78).
- **Allowed changes:** `cases.json`, `fixtures/`, mutants only. `reference.py` frozen unless a substantive reference defect is separately proven and approved. Do not edit task prompts, references or graders to make a mutant pass.
- **Required evidence for acceptance:** each named reproduced defect has a new case/mutant that passes on the reference and fails on the mutant; `ofeb-discriminate.py` witness recorded; `validate_assignment.py` PASS; full prior suite and hashes preserved; independent audit returns SOUND bound to the new artifact hash. No self-acceptance.
- **Scope limit:** one run per card; no second run or new benchmark campaign. Q14/Q20 remain protected HOLD unless the owner separately grants an explicit HOLD exception.

### Packet D2 — Q27 reference/grader contract correction (EXECUTED 2026-12-15; closed to further dispatch under OFEB park)

- **Status:** executed once under the 2026-12-15 owner D2 exception (`ae1cee9`, then coverage-only `fc401ef8266d8232bd5a5960463db6464c8dc3de`). OFEB-100 is parked; no further correction run is authorized.
- **Allowed changes:** `reference.py`, `grader.py` (`expected()` in lockstep), `cases.json`, fixtures/mutants. First execute a RED probe showing current reference drops the spec-required fill; then fix only against the stated spec, add related exec_id coverage if needed, GREEN, validator PASS, preserve history.
- **Required evidence:** RED witness before change; task prompt/spec not silently rewritten; independent audit SOUND bound to new artifact hash. If intended semantics are ambiguous, stop for one bounded technical adjudication rather than guessing.

### Packet D3 — stale-supervisor-guidance corrective executions (q28, q30, q39, q48, q49, q87, q91)

- **Owner decision required:** one bounded corrective run each against current returned first-line findings, plus the SOP 5 escalation prerequisite for the 3/3 cap. Recommended single authorization: one consolidated bounded Codex-guided escalation covering all seven (or an explicit owner-written escalation exception for the stale-guidance defect if no frontier call is desired).
- **Work order:** current `lifecycle_findings()` first-line findings (counts 5, 2, 5, 1, 1, 1, 1) only; the earlier run-3 work order was built from a stale audit list and is not evidence against these findings. Preserve every prior run, receipt and finding; no counter reset; reference changes require proof and remain separately justified.
- **Required evidence:** each finding addressed with its own discriminating test/mutant witness where coverage-side, validator PASS, current revision hash bound to independent review; no self-acceptance.

No other assignment packet is requested in this minimum set. No production inference setting, GPU lease, protected HOLD, frozen task tree, historical qualification record or grading requirement was changed.
