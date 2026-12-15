# DR100 recovered engineering assets — OFEB-100 (2026-12-15)

Source revision: `LLM-Setup` branch `ofeb100/stage1`, commit `f8d0270` (task hashes below are
`git show f8d0270:...`); frozen accepted subset commit `5e175d4` / tree baseline `201d7d4`.
Local model qualification extended under the existing frozen conditions; no frozen task was changed
by this recovery pass. Every reference implementation is an engineering **candidate**: it is not
production-qualified and has not been integrated into DR100. Acceptance status is shown honestly;
a correct reference with an incomplete grader suite is reusable code, not an accepted benchmark.

## 1. Adaptive trade management — recover these first

| Task | Asset | Entry point | reference sha256 | cases | Acceptance / suite state | DR100 use |
|---|---|---|---|---|---|---|
| Q12 | `tools/campaign/ofeb100/tasks/q12/reference.py` | `label,summarize,screen,rotations` | `1411eb0bbeba…` | — | **frozen accepted** (tree `6d235b87…`) | Conditional rotations after a level touch; E03/E04 label+bootstrap/BH pattern, integer-cent 120 s rule stated as OWNER |
| Q77 | `tasks/q77/reference.py` | `combine_signals` | `1ee0af812c6e…` | — | **frozen accepted** (tree `1ca11e25…`) | Signal combination / arbitration with abstention |
| Q16 | `tasks/q16/reference.py` | `campaign` | `35f2e22b9882…` | — | **frozen accepted** (tree `36459968…`) | Whether the next scale-in fits campaign exposure limits |
| Q15 | `tasks/q15/reference.py` | `manage` | `1c97bd25fe1e…` | 93 | suite PASS, first-line `RETURN_WITH_CORRECTION` at `054967b`/later run 5 (6 coverage/prompt findings) | Adaptive ES stop/target inside a deterministic risk budget (integer ticks/cents, reconciled pair, amend only when changed) |
| Q14 | `tasks/q14/reference.py` | `assess` | `dfe08b2dd367…` | 79 | HOLD; latest audit 3 coverage findings; mechanically PASS | Breakout continuation thesis: exhaustion→absorption→reload→flip chain, fault latch and precedence |
| Q20 | `tasks/q20/reference.py` | `solve` | `77073e362c51…` | 120 | run 6, first-line `RETURN_WITH_CORRECTION` (11 coverage findings) | Closed-loop signal/execution/risk ledger: authorized target, cancellation race, snapshot reconciliation, emergency inhibition |
| Q44 | `tasks/q44/reference.py` | `discriminate` | `dc4ba080f314…` | 20 | cap 5, first-line `RETURN_WITH_CORRECTION` (9 coverage findings; reference book-key fix at `9eeccf9`) | Order-flow toxicity: continuation vs reversal, signed continuation share, exact tick/cent weighting |
| Q46 | `tasks/q46/reference.py` | `classify` | `545f78192708…` | 22 | cap 5, first-line `RETURN_WITH_CORRECTION` (2 coverage findings) | Volatility regime hysteresis and false-alarm entry budget |
| Q78 | `tasks/q78/reference.py` | `decay_signal` | `96d073ac21d6…` | 56 | cap 5, first-line `RETURN_WITH_CORRECTION` (6 coverage findings) | Signal decay (whole-session half-life, floor) and re-estimation cadence; contamination/availability lookahead rules |

Recommended first integration slice, in order: **Q12 + Q77 + Q16** (accepted) for signal
combination and campaign sizing; **Q15 + Q14 + Q52 + Q66** for adaptive protection and risk gates;
**Q44 + Q46 + Q78** for flow classification and signal lifecycle; **Q20 + Q64 + Q84 + Q94 + Q86 + Q83 +
Q72** for the execution/recovery control layer. These are pure-function references with fixture
suites; adaptation to DR100 requires target-runtime tests plus the existing independent verification
requirements. Do not treat an open grader finding as a reference arithmetic defect unless a defect
is demonstrated; the five damaged references found after the freeze baseline were q44, q48, q72,
q76 and q82 (see correction reconciliation).

## 2. Frozen accepted subset (26 tasks, immutable)

`FROZEN-SUBSET.json` at commit `5e175d4` lists the digests. The accepted assets are:

`q07, q08, q09, q10, q11, q12, q13, q16, q18, q19, q23, q33, q43, q45, q47, q53, q57, q59, q61,
q63, q69, q71, q73, q75, q77, q89`

By capability: price/delta divergence and aggressor/profile/auction/baseline (q07–q11); conditional
rotations, campaign exposure and entry qualification (q12, q16, q13); execution simulation,
lifecycle and reconciliation (q18, q19, q43, q47, q53, q75, q89); capital/portfolio constraints and
statistics (q33, q45, q57, q59, q61, q63, q69, q71, q73); signal combination and market evidence
(q23, q77). All 26 remain byte-identical to `201d7d4`; they were not modified by this pass.

## 3. Critical safety and execution assets from unaccepted work

These references are mechanically correct and reusable as engineering candidates; their suites have
open coverage findings and their cards keep their existing run histories/HOLD dispositions.

| Task | Capability | Entry point | reference sha256 | cases | Card state |
|---|---|---|---|---|---|
| Q52 | Drawdown control not overridden by signal | `control` | `ffc94902a043…` | 68 | review, runs 6, first-line returned |
| Q56 | Session boundary / clock skew report handling | `reconcile` | `4f72eb9d784e…` | 43 | review, runs 6, first-line returned |
| Q62 | Transient vs permanent impact separation | `separate` | `6023389e52af…` | 54 | review, runs 5, first-line returned |
| Q64 | Calendar-spread basis and arbitrage boundaries | `assess` | `a04a17298812…` | 58 | review, runs 5, first-line returned |
| Q66 | Exposure limits before order send | `screen` | `91e4f8ac36c5…` | 55 | review, runs 5, first-line returned |
| Q72 | Duplicate prevention across restart | `process` | `60893dd8ba29…` | 65 | review, runs 5, first-line returned |
| Q76 | Cancel-replace races and accounting | `process` | `313bb3a3ace9…` | 92 | review, runs 5, first-line returned |
| Q83 | Emergency control survives every event ordering | `decide` | `c28b630b33d4…` | 94 | ready, runs 6, first-line returned |
| Q84 | Fail-safe when authoritative state is unknown | `decide` | `2d98d627d15b…` | 126 | review, runs 5, first-line returned |
| Q85 | Full order-lifecycle reconstruction for audit | `reconstruct` | `ec41b11046ed…` | 95 | ready, runs 5, first-line returned; prior causal-oracle accusation verified resolved by `361ef78`/`9eeccf9` evidence, but 13 coverage findings remain |
| Q86 | Timestamp discipline across systems | `audit` | `b9b325e75404…` | 111 | review, runs 5, first-line returned |
| Q93 | Two components disagree about position | `decide` | `4d68606d0fe3…` | 107 | ready, runs 6, first-line returned |
| Q94 | Recovery that must not double count | `recover` | `05d9f3badef2…` | 179 | review, runs 5, first-line returned |

Also preserved: the 11 HOLD cards q01, q02, q03, q05, q06, q14, q17, q20, q21, q22, q41; their
markers, histories and dispositions are untouched. `q51` remains a protocol-incompatible entry
signature (not mathematically wrong per ENGINEERING-VALUE.md); do not promote it without the stated
signature fix.

## 4. Existing DR100 / E01–E10 baseline recovered and hash-checked

| ID | Local artifact | Verified hash / path |
|---|---|---|
| E01 | Flow.42 → DR100 / Bookmap / TTW matrix | `/home/joe/DR100/program/ttw/FLOW42-MATRIX.md` sha256 `0cb202b065876b4e46f98128e49c3a1d909d9a7045f01da0c4b7e1bc38f378e8` |
| E02 | Point-in-time order-flow engine v0 | `/home/joe/DR100/program/ttw/engine/flow_engine.py` sha256 `de5b6008396b8dd07e274255e94d36c9189ec86a7fed608fa4204024be5aebec` |
| E03 | Outcome labeller | `/home/joe/DR100/program/ttw/engine/label_outcomes.py` sha256 `d5c31d741551b691aae19d5b4ccfa043c536cc082d7d229f757297bb437efa7a` (float ticks; no integer-cent or calendar-spread capability — do not cite for integer cents) |
| E04 | Predeclared F4 screen | `/home/joe/DR100/program/ttw/engine/aggregate.py` sha256 `056c8c56938b5c0da0c021edbc7bbb901bb5e984fad65bf7cb877c200c462525` |
| E05 | Flow42 theory of operation (REA) | `/home/joe/DR100/reports/flow42-rea-20261116/docs/THEORY_OF_OPERATION.md` sha256 `a1971aeaca13ff7a8e5d1b8b478d077c3e9626346293b8c2ddb10a604993c55f` |
| E06 | Flow42 REA series | `/home/joe/DR100/reports/flow42-rea-20261116` and `…-20261117` (read-only) |
| E07 | Flow.42 telemetry corpus | 131 absorption markers (55 discovery / 74 holdout); holdout untouched |
| E08 | Bookmap exporter evidence | `/home/joe/Documents/bookmap-orderflow-exporter*` (present worktrees), `/home/joe/repos/Bookmap` |
| E09 | TTW signal interfaces | TTW knowledge base + `TTW-SETTINGS-INVENTORY.md` |
| E10 | Rithmic bridge | `/home/joe/repos/rithmic-nt8-bridge`; `evidence/p1-rc2/vectors.json` sha256 `d7db9303f95dedd806ef28d58cc6d64da03c7f778f7448e22b26093363fd5b77` |

## 5. Qualification record updated (authorized remaining local work)

`QUALIFICATION.json` completion block (same endpoint, model id, single-shot temperature 0, declared
max_tokens/seed, task prompt verbatim, task's own grader, one attempt, no feedback/retry) records the
seven remaining frozen-subset tasks on GPU1: `q07,q08,q09,q10,q11,q16,q23` → **4/7** (pass q08, q09,
q10, q11; q07/q16 artifact at 8192 completion tokens with no fenced block; q23 mismatch 2/54).
Combined current `gsq-iq3s-candidate` score on the 26 frozen tasks: **13/26**; the earlier
`gsq-iq3s-262144` 2/7 block remains separate and is not unioned. Basalt `qwen4-35b-a3b` remains
17/26. Total elapsed for the seven-task completion round: 01:11–01:14 ET on 2026-12-15; both GPU
services untouched, no config change, no restart, no new model download.
