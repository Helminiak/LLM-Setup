# OFEB-100 technical dispute packet — Q15, Q27, Q46 (2026-12-15)

Status: prepared for bounded Codex and Claude adjudication. Adjudication NOT dispatched: quota refresh at 2026-12-15T20:48:29Z reports Anthropic no-credentials and OpenAI Codex reauth-required; remaining subscription capacity is not verified. OFEB is parked per the owner directive; no additional corrective execution was dispatched.

Controlling scope: comment 7667150812, updated 2026-12-15T20:49:06Z, 30662 chars, sha256 58b892c61bbd30e6e35c4e93220bba514ae99e752da32592a8178425a55ec02d. Current branch head: 8ee81b245c06c2de839b6a8f7c49133d4833cac1.

## Question for adjudication

For each remaining finding on Q15/Q27/Q46, classify it as: (A) demonstrated material reference or specification defect; (B) necessary missing test of a frozen requirement; (C) redundant or optional coverage expansion; or (D) unsupported or incorrect reviewer finding. Require concrete evidence, reconcile differing judgments, and do not change acceptance thresholds, bypass mandatory first-line gates, or count adjudication as independent acceptance.

## Pinned exact evidence

Full sha256 manifest and per-finding data: `tools/campaign/ofeb100/dispute-packet-1215-EVIDENCE.json` (generated from the preserved artifacts; no task tree changed). Current task files are preserved at these commits: q15 `b01c111649338ec63953e522ebc6ce181d73c147`; q27 `fc401ef8266d8232bd5a5960463db6464c8dc3de`; q46 `a716aba14dd12794b07268d8a1a5ab4694d8304f`.

| Task | Card | Spec sha256 | Reference sha256 | First-line JSON (count) | Historical lifecycle |
|---|---|---|---|---|---|
| q15 | `t_a00003c4` | `459325bfa20e49d2731cf9356848b7a7a1287fbddb96502ef45d82b44fdd887a` | `1c97bd25fe1edafc51f14f38a3affefaeff072f05d108ad4318e2c5c14b5b496` | `a1ecb21369cb2846f397bfaeb8d7201e048c127c0e58a67dbf5a080b413747a9` (8 findings, RETURN_WITH_CORRECTION) | `a44444111801bfde9cb4f75f2640df4c923ddf47c2b493e37e91d4145feb8389`; worker_runs=7 |
| q27 | `t_5b9ec749` | `e944d855f1870fdde146f6fdacc94621c196c7259b88c85b5806a5dcb80564bd` | `0534ac25c30104fbc698f7faecb66e02cde6078639ffc5261f1a67ff28708d75` | `c72c4008ffe1721f9063775d408efad0eac33ee0bb2d0ab765a76eefa922746c` (6 findings, RETURN_WITH_CORRECTION) | `3ed564cdfe770ed3c2503ceb0624907c78e6f334ab03d7fc96344a149901e737`; worker_runs=7 |
| q46 | `t_ecec55e8` | `106befe125770170deabe0792cefdfd855991d5c3fc5513e8ff5e44956de2fe0` | `545f78192708a5e1d903c06391e81bd4e97161307163da59dd5ea4820ca0cc6d` | `98f9d0860496cf9328ca483e2112b833ab87523404776a192ae76bbc3e807664` (3 findings, RETURN_WITH_CORRECTION) | `fd71ca55476f4762b71f44b8f525b53e2e7eb6c21282e82de076451600085d38`; worker_runs=8 |

Existing executed evidence is in each task tree (`cases.json`, `fixtures/`, `mutants/`, `PROBES.json`, `RECEIPT.md`; exact hashes in EVIDENCE.json). Latest review findings: `/home/joe/.local/state/ofeb100/firstline/<card>.json`. Historical findings/lifecycle: `/home/joe/.local/state/ofeb100/lifecycle/<card>.json` and `coverage-packages-1215/qXX.json` (hashes pinned).

## Independent deterministic verification

All 17 first-line factual claims were checked independently on CPU through `protocol.check()` against the current task suites in memory (no task files modified): q15 8/8 mutants pass 204/204 assertions; q27 6/6 pass 50/50; q46 3/3 pass 58/58. Full verdicts in EVIDENCE.json (`independent_mutant_checks`). Thus the factual premise of every finding is reproduced: each named wrong implementation passes the current executed suite.

## Summary judgment and reconciliation

Primary classification: **17/17 B — necessary missing test of a frozen requirement**; 0 A, 0 C, 0 D. Every finding names an explicit frozen rule or precedence row and a concrete implementation that passes all current cases while violating that rule. On this representative sample, Flash 1214 first-line review is applying the frozen material coverage requirements, not demanding optional or unsupported mutation expansion. This is a finding about requirement coverage only; it does not claim reference implementations are defective and does not change acceptance thresholds or bypass any gate.

Reconciliation of differing judgments: the latest worker reports correctly say the documented package findings were addressed; the first-line review agrees and identifies 17 additional gaps. Our independent reproduction confirms both factual claims. The remaining dispute is therefore not factual but standard-based: whether absent branch/precedence discrimination for explicit frozen clauses is material under owner scope. Our assessment is yes for all 17; adjudicators are asked to confirm or reclassify each item, especially Q27-1 (P&L loss sign) and Q27-4 (short-to-long flip average), where the prompt wording is implicit and an adjudicator could prefer A (specification clarification) rather than B. No item is supported as C or D on current evidence.

## Q15 findings (8)

| ID | Finding / criterion | Frozen anchor | Existing executed gap and independent evidence | Class | Note |
|---|---|---|---|---|---|
| q15-1 | Select snapshot by greatest sequence even when lower-sequence snapshot has later event/recv time. | spec.md:15 | snapshot_greatest_sequence_not_input_order reverses input list; all timestamps aligned with sequence. max event_time selection mutant passes 204/204; proposed snapshot_max_seq_not_time discriminates. | B | None |
| q15-2 | Replay eligible deltas in increasing sequence, not event-time order. | spec.md:15 | out_of_order_delta_replaces_position has event_time order equal to sequence order. time-sorted delta mutant passes 204/204; proposed delta_seq_order_not_time discriminates. | B | None |
| q15-3 | Apply selected-session filter to delta events, not only snapshots. | spec.md:13 | other_session_event_filtered contains session-2 snapshot only. snapshot-only session filter mutant passes 204/204; proposed other_session_delta_filtered discriminates. | B | None |
| q15-4 | Apply session-open lower bound to delta events, not only snapshots. | spec.md:13 | 899/900/901 boundary fixtures are all snapshots. snapshot-only open-bound mutant passes 204/204; proposed delta_source_before_session_open discriminates. | B | None |
| q15-5 | Open long position must reject exit_side=0 as not opposing. | spec.md:21 | exit_side=0 tested only on short position. direction-specific zero acceptance mutant passes 204/204; proposed long_open_zero_exit_side discriminates. | B | None |
| q15-6 | stale_state must precede exit_touched when both true. | spec.md:50 vs 53 | no fixture is both stale and touched. touch-skips-stale mutant passes 204/204; proposed stale_precedes_exit_touched discriminates. | B | None |
| q15-7 | exit_touched must precede unchanged when both true. | spec.md:53 vs 55 | no touched fixture also computes unchanged levels. unchanged-before-touch mutant passes 204/204; proposed touched_at_target_unchanged_candidate discriminates. | B | None |
| q15-8 | Open short must require non-null stop_ticks and target_ticks. | spec.md:21 | null-level fixtures are long only. short-branch null skip mutant passes 204/204 (raises on proposed fixture); proposed short null stop/target fixtures discriminate. | B | None |

## Q27 findings (6)

| ID | Finding / criterion | Frozen anchor | Existing executed gap and independent evidence | Class | Note |
|---|---|---|---|---|---|
| q27-1 | realized_pnl_cents carries loss sign; abs() must fail on losing close. | q27 task prompt: exact integer arithmetic; realized P&L integer cents | all closings realize >=0. abs(realized) mutant passes 50/50; proposed losing close discriminates. | B | wording clarity: sign convention implicit; adjudicator may prefer A spec clarification; not C/D. |
| q27-2 | FILLED precedes CANCELLED when filled>target and active order has CANCEL_ACK. | q27 task prompt: order_status precedence FILLED, CANCELLED, WORKING | active_cancel_at_filled_target has filled==target; replacement_target_below_filled has no active cancel. equality-first mutant passes 50/50; proposed overfill+active-cancel fixture discriminates. | B | None |
| q27-3 | Short close-to-flat resets avg_entry_ticks to [0,1]. | q27 spec.md:46 and task prompt [0,1] for flat | close_to_flat_average is long initial position. incoming<0-gated reset mutant passes 50/50; proposed short flat fixture discriminates. | B | None |
| q27-4 | Short-to-long flip sets avg_entry_ticks to fill price. | q27 task prompt: exact integer arithmetic, reduced open average; existing flip fixture | flip_keeps_new_average flips long->short only. incoming<0-gated avg mutant passes 50/50; proposed short->long flip discriminates. | B | wording clarity: prompt does not spell out remainder average; symmetric convention implied; adjudicator may prefer A spec clarification; not C/D. |
| q27-5 | FILL on secondary SUBMIT applies before its SUBMIT event; all order IDs known. | q27 task prompt: All order IDs in chain are known; FILL authoritative after request/ack | fill_on_secondary_submit lists SUBMIT B before FILL B. incremental SUBMIT discovery mutant passes 50/50; proposed FILL-before-SUBMIT fixture discriminates. | B | None |
| q27-6 | Old CANCEL_ACK before REPLACE_REQUEST remains effective if no REPLACE_ACK arrives. | q27 task prompt: cancel old before REPLACE_ACK records old cancellation; remains CANCELLED if no replacement acknowledged | old_cancel_before_ack_no_ack lists REPLACE_REQUEST before CANCEL_ACK. cancelled.clear() at REPLACE_REQUEST mutant passes 50/50; proposed cancel-then-request fixture discriminates. | B | None |

## Q46 findings (3)

| ID | Finding / criterion | Frozen anchor | Existing executed gap and independent evidence | Class | Note |
|---|---|---|---|---|---|
| q46-1 | Transition timestamp must be obs[i][0], not index-derived i+1. | q46 spec.md:26 | all fixtures have contiguous times 1..n. t=i+1 mutant passes 58/58; proposed sparse/shuffled-time fixture discriminates. | B | None |
| q46-2 | budget<0 invalid check precedes warmup even when len(obs)<window. | q46 spec.md:21,23,29 | invalid-before-warmup uses enter<=exit; negative-budget fixture has len(obs)>=window. warmup-skipped budget check mutant passes 58/58; proposed interaction_budget_invalid_before_warmup discriminates. | B | None |
| q46-3 | window==1 must evaluate normal rules including equality at enter_cents. | q46 spec.md:21,26 | only window==1 fixture has enter_cents=5000 above zero range. window==1 shortcut mutant passes 58/58; proposed interaction_window_one_equality discriminates. | B | None |

## Bounded adjudication request (for when verified capacity exists)

Read only this packet, the pinned task trees/specs/evidence, the three latest first-line JSON files, and the three historical lifecycle records. Do not modify any artifact, do not run corrective work, and do not treat an adjudication verdict as independent acceptance. For each of the 17 findings return one classification (A/B/C/D), the exact frozen clause/evidence relied on, and any reconciliation with Flash 1214 or the supervisor classification above. If an adjudicator judges capacity unavailable or the question out of scope, return no verdict and state the blocker.

## Separate records and preservation

- Q48 authorization-boundary discrepancy: `AUTHORIZATION-BOUNDARY-Q48-1215.md` (preserved artifact and evidence pending owner disposition; no revert or acceptance).
- Q39 expected-oracle verification: `Q39-ORACLE-VERIFICATION-1215.md` (independent from-spec oracle matches all 15 current EXPECTED entries; no artifact change).
- Q28-09 remains unresolved and Q28 remains parked; all 26 frozen accepted assets, HOLDs, run counts and accepted history are preserved.
- Subscription-capacity check: `hermes quota refresh` at 2026-12-15T20:48:29Z reports Anthropic `no-credentials` and OpenAI Codex `reauth-required`; local Claude Pro / Codex ChatGPT logins exist, but verified remaining capacity is unavailable, so OFEB is parked with no Codex/Claude adjudication dispatched.
