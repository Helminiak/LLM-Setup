# Owner testing matrix — 2026-12-18

**Purpose:** Quantifiable incremental improvement, accuracy first. This is a derived owner view, not a replacement for [TESTING_BOOK.md](../TESTING_BOOK.md), the JSONL registry, or source issue decisions. No runtime changes or promotions. Blank means unavailable, not zero. Repeated records across panels are intentionally not summed as independent experiments.

- [Overview](overview.csv): principal conclusions and evidence.
- [Result matrix](result-matrix.csv): 106 result/control rows, including 33 archival records, published Dec 11–12 results, current pending v5 test. Accuracy is accepted/attempted; contextual percentage-point deltas are descriptive only, not claims of a one-variable improvement.
- [Corrected 122-task scorecard](122-scorecard.csv): eight configurations, not the withdrawn first scorecard or 27-task ranking.
- [Task detail](task-detail.csv): 143 aggregate task rows; not individual hidden fixture prompts or protected records.
- [Configuration history](config-history.csv): exact recorded configuration identifiers/hash prefixes for 33 archived records; shape completeness is not qualification.
- [Drift and gaps](drift-and-gaps.csv): blocked/void/unlinked items and acceptance rules.

- [Self-evolution results](self-evolution-results.csv): seven receipt-backed Charlie and swarm records, with separate acceptance, elapsed-time scope, local tokens, held-out outcomes and comparable controls. Includes rejected and no-gain results. This CSV is newer than the Dec 18 Excel snapshot. Do not sum overlapping records or read serialized test timing as a four-GPU comparison.

Dec 19: the CSV includes separate rows for dual-GPU stress, the 30-minute soak, and the pinned multi-effort Pi preflight. These are hardware/format/compatibility checks, not an accepted adapter or a matched ROI result. The Excel workbook is still the Dec 18 snapshot; read the CSV for Dec 19 rows. The 15-minute collaboration trial has a separate scored row (two accepted chains, two genuine tool receipts).

## Future update contract
For every completed test or blocked attempt, append/update only a uniquely identified evidence-backed result, with UTC timestamp, immutable model/adapter/engine artifact and build identity, runtime/host/GPU/context/KV/effort/MTP/batch/sampling, suite and seeds, control run ID, actual attempts, first-pass acceptances (untruncated), paired new wins and regressions where evidence supports them, elapsed and token metrics, gate, independent review when required, decision and source link. Prefer one variable, matched control, same seeds; distinguish summed task wall from total elapsed time. Run identity and evidence links are prerequisites, not optional. Preserve superseded, blocked and void records, mark them explicitly. Never infer missing numeric values or silently rank incomparable arms. Refresh this projection from the canonical evidence when a test or decision changes; do not rerun merely to fill the sheet. No new infrastructure required.

Known missing links: Dec 11 full 55-row table / 59-arm history and 976-row reconciliation underlying corrected v2 are referenced in issue #36 but the exact raw artifacts are not present in the checked GitHub refs. This export does not claim exhaustive raw-record coverage. Link exact immutable evidence before using it to qualify a candidate. No OFEB protected records used.

Dec 18 13:54 ET: Flash-Next reference artifact verified and frozen ten-case comparison prepared but not run; see #36 comment 7850340124. No measurements or acceptance claims added.
