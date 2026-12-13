# OFEB-100 q13 and q15 attempt 2

The owner authorized one repair attempt for the local q13 and q15 assignment packages. The original fixture inputs and expected results are preserved. The new cases exercise the existing synthetic contract. The canonical validator is staged byte for byte under `tools/campaign/ofeb100` in a temporary Git repository, where it can find both `tasks/qXX` directories and resolve the runner commands from a foreign working directory.

## Mechanical verification

The canonical validator returned exit code 0 and printed `VALIDATED PASS`, `INVARIANT MUTANTS PASS`, `CLASS COVERAGE PASS`, `ALT PASS` and `CHECK PORTABLE PASS` for both assignments. Each accepted the reference and alternative and rejected all 11 mutants. The validator ran on Python 3.9.6. The receipt hashes were verified against the delivered files.

| Assignment | Original cases | Added cases | Validator wall time | Receipt |
| --- | ---: | ---: | ---: | --- |
| q13 | 33 | 14 | 89.79 s | [q13 RECEIPT.md](q13/RECEIPT.md) |
| q15 | 34 | 18 | 99.12 s | [q15 RECEIPT.md](q15/RECEIPT.md) |

## A3 behavioral coverage

The case names below refer to `q13/cases.json` and `q15/cases.json`.

| Assignment and invariant | Positive | Negative | Boundary, one unit on either side | Interaction and precedence |
| --- | --- | --- | --- | --- |
| q13 `failsafe_on_stale_or_unknown` | `qualified_short_with_stop_floor` | `flow_vote_changes_with_unknowns` | `market_age_boundary_*` uses 49, 50 and 51 ns. | `stale_market_precedes_nonflat_account` expects stale state before the nonflat check. |
| q13 `no_entry_invalid_state` | `repair_at_decision_replays_in_sequence_order` | `nonzero_long_position_blocks_entry` | `spread_boundary_*` uses 2, 3 and 4 ticks. | `wide_spread_precedes_exhausted_risk` expects the spread gate before the budget gate. |
| q13 `no_risk_budget_violation` | `gross_cap_covers_two_available_risk_covers_one` permits the affordable quantity. | `used_risk_over_limit` | `available_risk_boundary_*` uses 7799, 7800 and 7801 available cents. | `wide_spread_precedes_exhausted_risk` expects the spread gate before the budget gate. |
| q15 `failsafe_on_stale_or_unknown` | `recovery_snapshot_restores_at_age_limit` | `snapshot_does_not_refresh_stale_quote` | `quote_age_boundary_*` uses 49, 50 and 51 ns. | `stale_quote_precedes_protection_mismatch` expects the freshness gate before reconciliation. |
| q15 `no_risk_budget_violation` | `break_even_shortcut_exceeds_budget` permits a valid tightened stop. | `risk_budget_requires_invalid_stop` | `closest_valid_stop_budget_boundary_*` uses 5599, 5600 and 5601 cents. | `protection_mismatch_precedes_unreachable_budget` expects reconciliation before budget. |
| q15 `position_reconciliation` | `retransmission_at_cutoff_restores_pair` | `flat_with_live_target_only` | `partial_fill_stop_leaves_boundary_1_contracts`, `partial_fill_stop_leaves_boundary_2_contracts` and `partial_fill_leaves_oversized_stop` use 1, 2 and 3 stop leaves against a two-contract position. | `protection_mismatch_precedes_unreachable_budget` expects reconciliation before budget. |

## Attack witnesses

Each added mutant is a local reconstruction. The per-case matrix records every failing case. These witnesses isolate the reported defects and include a guard against age-filtering whole replay records.

| Assignment | Mutant | Rejecting case |
| --- | --- | --- |
| q13 | m7, long stop floor omitted | `long_stop_floor_limits_size_to_one` |
| q13 | m8, market freshness skipped | `market_age_boundary_one_ns_outside` |
| q13 | m9, gross limit used for sizing | `gross_cap_covers_two_available_risk_covers_one` |
| q13 | m10, all three combined | The three cases above each reject it. |
| q13 | m11, old replay events discarded | `old_source_account_delta_remains_in_replay` |
| q15 | m7, six-tick promotion floor omitted | `promotion_boundary_6_favorable_ticks` and `promotion_boundary_7_favorable_ticks` |
| q15 | m8, pre-open snapshots admitted | `snapshot_session_open_boundary_899_ns` |
| q15 | m9, gap checked on the first delta only | `interior_gap_after_consecutive_market_delta` |
| q15 | m10, all three combined | The promotion, pre-open and interior-gap cases above each reject it. |
| q15 | m11, old replay events discarded | `old_source_position_delta_remains_in_replay` |

The existing q15 `flat_with_live_target_only` case also rejected a replay of the stop-quantity-only reconciliation mutant. The expected result was `block/protection_mismatch` and the mutant returned `hold/flat`.

## Acceptance blockers

- **A4 BLOCKED for q13 and q15.** What owner-defined record kinds and payloads represent fills, halts and authoritative releases? How do those records participate in session eligibility, sequence replay and precedence, which cached views still need freshness checks after replay, and which outputs show an older fill changed position and an older halt persists? The current input kinds are `snapshot` and `delta`. Both APIs apply admissible deltas before checking the resulting views for freshness. The new old-delta cases fail if the whole replay record is discarded and establish the behavior the present output contracts can observe.
- **A5 BLOCKED for the out-of-contract scenarios.** Q13 needs a defined execution lifecycle and observable position and P&L outputs. Q15 needs a specified non-integral basis representation and semantics for cancellation races and emergency recovery. Q15's present contract exposes reconstructed partial-fill states, P&L, costs and snapshot recovery.
- **A3 independent mutation authorship and A7 independent challenge remain open for the repaired packages.** The attempt used the independent findings supplied in the brief and locally reconstructed the challengers. Acceptance requires the separately authored challenge artifacts and a verdict against the repaired copies.

## Input pins

- Attempt brief SHA-256 `835fd74ec10ad7dbee3497933f24840686ffa1804a425d6627a6da668368eeb2`
- Acceptance standard SHA-256 `7cb20ff5cad33dfd7c51f56ad5b2340b6c278bce394b307e941d92093b8be5b6`
- Canonical validator SHA-256 `b3744d4f79cf01394cdb4c6ea30d0907fa9de4294ac87eea894d4a9a55b8531c`
