# OFEB-100 evidence register — reuse-first baseline

Established under the mandatory reuse-first policy. No assignment may be authored, corrected or expanded without a
register entry stating what existing engineering it builds on, what is already verified, and what gap remains.

Recovery sources: Hindsight (eng bank), local repositories, the DR100 evidence tree, REA inspection receipts and the
Flow42 theory-of-operation reports. Paths and digests below were verified on disk at this writing.

## 1. Recovered artifacts

| ID | Artifact | Path | Digest / scale | Establishes |
|---|---|---|---|---|
| E01 | Flow.42 → DR100 / Bookmap / TTW comparison matrix | `/home/joe/DR100/program/ttw/FLOW42-MATRIX.md` | sha256 `0cb202b0…` | per-tool status DIRECT / PARTIAL / CUSTOM with verification notes for 15 Flow.42 components |
| E02 | Point-in-time order-flow engine v0 | `/home/joe/DR100/program/ttw/engine/flow_engine.py` | sha256 `de5b6008…`, 663 lines | causal aggressor groups, ER/ChopState with hysteresis, developing VPOC/VAH/VAL/HVN, VWAP, opening range, iceberg proxy, near-touch depth, absorption, stop-run proxy, breakout acceptance/failure, level-touch confluence |
| E03 | Outcome labeller | `/home/joe/DR100/program/ttw/engine/label_outcomes.py` | sha256 `d5c31d74…` | entry 1 s after signal, +0.5 tick, 8-tick target, stops 8/12, 900 s horizon, 1.0 tick round-trip cost, thinning gap compared directly against raw event timestamps (`--thin 120` is 120 ns on nanosecond times; intended 120 s means 120000000000 — unit mismatch recorded), direction-matched per-session baseline, stop-first conservative tie. **Prices and costs are float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and the labeller contains no integer-cent accounting and no calendar-spread handling**: integer-cent arithmetic, 5000-cent point value and the 1250/250 tick split are an `[OWNER]` OFEB requirement, not an E03 capability, and no task may cite E03 for them |
| E04 | Predeclared F4 screen | `/home/joe/DR100/program/ttw/engine/aggregate.py` | sha256 `056c8c56…` | n ≥ min-n pooled independent events, events in ≥6 sessions, positive pooled excess **and** positive leave-one-session-out minimum at every stop, ≥70 % of sessions positive, keep ≤5, session-block bootstrap CI, Benjamini–Hochberg, plus a `--i-have-frozen-the-definitions` gate before validation or holdout data may be touched |
| E05 | Flow42 theory of operation (REA) | `/home/joe/DR100/reports/flow42-rea-20261116/docs/THEORY_OF_OPERATION.md` | sha256 `a1971aea…` | 15-component pipeline, component roles, epistemic status per component |
| E06 | Flow42 REA series | `/home/joe/DR100/reports/flow42-rea-20261116`, `…-20261117` | — | decompilation-derived component dossiers: AbsorptionMap 9,784 L / SHA `71c4703d…`, 63 registry rows, 10 public `Series<double>` including `BloodHoundAbsorptionLongSignal` / `ShortSignal`, `AbsorptionZoneLow/High`, `AbsorptionVolume`, `AbsorptionStateValue`; Auction Engine 17 states, 11 published plots, Structure and Tape Agreement as separate scores |
| E07 | Flow.42 telemetry corpus | DR100 captures | 131 absorption markers (55 discovery / 74 held-out), 2,492 footprint records, 106,640 levels, hash-verified and deterministic | held-out markers exist for out-of-sample testing |
| E08 | Bookmap exporter evidence | `/home/joe/Documents/bookmap-orderflow-exporter*` (16 worktrees), `/home/joe/repos/Bookmap` | — | MBO capture: 73 % of TRADE records carry aggressor **and** passive order IDs; `execution_start/end` groups 391,764 aggressor orders (mean 3.7 prints, 25k with ≥10) in a 5.9 h session |
| E09 | TTW signal interfaces | TTW knowledge base + `TTW-SETTINGS-INVENTORY.md` | — | IcebergDetector (native icebergs from MBO; executed ≥ 4× displayed max and ≥ 30 lots; Min Duration 10 s default), LiquidityTracker, Native Stop Runs, Sweeps, Market Volume Imbalance, Average Volume & Liquidity Meters |
| E10 | Rithmic bridge | `/home/joe/repos/rithmic-nt8-bridge` | — | order lifecycle, reconnect and reconciliation behaviour; `evidence/p1-rc2/vectors.json` (66 protocol vectors) |

## 2. Register by assignment

Status key: **VERIFIED** (reuse without further investigation) · **PARTIAL** (reuse the established part, investigate
the named gap) · **UNVERIFIED** (minimum additional evidence named) · **CONTRADICTORY** (needs independent resolution).

| Assignment | Existing evidence | Status | Reuse decision |
|---|---|---|---|
| Q01 MBO reconstruction | E02 `_book_add/_book_sub/on_mbo`, E08 73 % aggressor+passive IDs | PARTIAL | reuse the event model; gap: per-order queue priority is not established by our capture |
| Q02 gap detection / replay | E02 `on_mbo` sequence handling, E10 reconnect behaviour, MDP 3.0 `[EXCHANGE]` | PARTIAL | reuse the replay discipline; gap: real tag-level recovery is not in our evidence — the synthetic contract stands and must say so |
| Q03 absorption | E01 AbsorptionMap PARTIAL, E02 `_detect_absorption`, E06 AbsorptionMap signals, E07 131 markers | PARTIAL | **bind**: q03 must use the established absorption ingredients (aggressive execution, resting depth, replenishment, price response) and our percentiled volume gates; the staged warning→candidate→confirmed scoring is Flow42 behaviour we have not verified |
| Q04 absorption vs exhaustion | E01 VolDynamics PARTIAL ("exhaustion after ≥1 ATR run"), E05 | PARTIAL | reuse the exhaustion definition (after ≥1 ATR run); state that the ATR condition is a behavioural reference, not ground truth |
| Q05 icebergs | E09 TTW IcebergDetector thresholds, E02 `ice_top`, E08 passive order IDs | VERIFIED for the ingredients | our proxy is established (executed ≥4× displayed max, ≥30 lots); q05 correctly derives from MBO rather than applying the vendor threshold — record that choice |
| Q06 sweeps vs cancellations | E01 TTW Sweeps / Native Stop Runs DIRECT-display, E02 stoprun proxy (≥3 same-direction aggressor orders within 3 s, ≥120 lots, ≥3 ticks) | PARTIAL | reuse the stop-run proxy definition; gap: MBO carries no order-type flag, so true stop orders cannot be identified — no assignment may require identifying them. **Corrected:** the earlier note that q06 was 'unaffected in substance' was wrong — q06 ignores our proxy and sets no time limit on a sweep, so a sweep and an ordinary burst are indistinguishable in it. Correction required. |
| Q07 delta and imbalance | E01 VolImbalance PARTIAL, E09 Market Volume Imbalance, E02 aggressor groups | PARTIAL | reuse our aggressor-group delta; note that TTW MVI ≠ footprint diagonal imbalance and that diagonal clusters are unbuilt |
| Q08 aggressor classification | E08 73 % with aggressor ID, E02 `_agg_complete` | VERIFIED | our data establishes the unknown-direction case is real (27 % without aggressor), which is what q08 grades |
| Q09 volume profile | E02 `profile_levels` (developing VPOC/VAH/VAL/HVN), E01 Bookmap Market Profile PARTIAL | VERIFIED | reuse our point-in-time profile construction; value-area contiguous-70 % rule is ours, not a vendor rule |
| Q10 auction states | E06 Auction Engine 17 states + Structure/Tape Agreement split, E01 PARTIAL ("17-state classifier = not built") | CONTRADICTORY | our own matrix says the classifier is **not built** and needs prior-session levels. q10 grades balance/imbalance/failed auction, which is a subset we do define; it must not imply it implements the Flow42 17-state classifier |
| Q11 minute-of-day baseline | E03 baseline construction (direction-matched, per-session), E04 session-block statistics | VERIFIED | reuse; the ≥5-session floor for adaptive baselines is established |
| Q12 rotational statistics | E03 MFE/MAE labeller, E04 bootstrap and BH | PARTIAL | reuse E03's stop-at-exit labeller (including crossing excursion) and E04's bootstrap/BH; gap: 120 s thinning is q12's explicit `[OWNER]` 120000000000 ns gap because E03 `thin()` applies its argument directly to nanosecond timestamps and does not establish 120 s |
| Q13 entry qualification | E01 AbsorptionMap/VolImbalance PARTIAL, E06 Structure vs Tape Agreement, E02 confluence `level_touch` | PARTIAL | reuse the multi-source confluence idea; gap: no dealer-gamma source exists, so Confluence is CUSTOM |
| Q14 thesis invalidation | E02 combo/acceptance logic, DR100 research handoff | PARTIAL | reuse; the exhaustion→absorption→reload→flip chain is owner-defined and must be labelled `[OWNER]` |
| Q15 stop/target under risk budget | E03 stops 8/12 and 1.0 tick RT cost, DR100 three-contract execution work | VERIFIED | reuse the cost model; ES economics `[EXCHANGE]` |
| Q16 campaigning | DR100 three-contract approach, E03 partial exits | PARTIAL | reuse; gap: campaign definitions are owner-defined |
| Q17 backtest forensics | **E04 F4 screen and the frozen-definitions gate**, E03 labeller | VERIFIED | reuse directly: overlapping windows, LOSO, BH and the freeze gate are exactly what q17 grades |
| Q18 execution simulation | E03 stop-first conservative tie, E08 sweep attribution | PARTIAL | reuse; gap: queue position and latency are not measured in our capture |
| Q19 order lifecycle | E10 Rithmic bridge, 66 protocol vectors | PARTIAL | reuse; vendor wire semantics remain synthetic and must be declared outside the graded interface |
| Q20 closed loop | E06 11 published plots, E02 engine outputs | PARTIAL | reuse the signal/risk separation; our engine does not implement a closed-loop controller, so q20 is CUSTOM |

Stage 2 (Q21–Q40) will be registered before authoring. The five domains map onto evidence directly:
research judgement → E04 and E03; conflicting evidence → E01 disagreements and E05 epistemic status; statistical
failure modes → E03/E04 and the frozen-definitions gate; complex execution → E08/E10; architectural reasoning →
E02, E06, E10; defective hypotheses → the `[HYPOTHESIS]` items in E01 and E05; capital constraints → E03 cost model;
data integrity → E08 capture integrity; evidence sufficiency → E04 sample floors; adversarial audit → E04 screens.

## 3. Stage 1 compliance review

The Stage 1 assignments are mathematically sound in the cases Claude has not yet finished reviewing, but they are
**not traceable**. Measured against the register:

- **Q03, Q07, Q09, Q13, Q14 cite no existing engineering at all.** They re-derive microstructure from first
  principles. That is not a correctness defect, but it is an omission of the reuse-first policy and it means a
  candidate cannot be credited for reproducing behaviour we have already established.
- **Q05 makes a defensible choice that must be recorded, not silently kept**: it derives iceberg structure from MBO
  instead of applying TTW's established threshold. Better engineering, but the register must say so.
- **Q06 must not require stop-order identification.** Our evidence is explicit that MBO carries no order-type flag
  and that our stop-run detector is a proxy.
- **Q10 must not imply the Flow42 17-state classifier.** Our own matrix records that classifier as not built.
- **Q06, Q16, Q19 and Q20 are unaffected in substance** but need the boundary statements the register now supplies.

Required correction per assignment: add a **`## Provenance`** section to `spec.md` naming the register IDs it builds
on, what is reused, what is cited as behavioural reference only, and what is declared outside the graded interface.
That is a documentation correction, not a redesign — it does not weaken any assertion and does not change any
expected value.

## 4. Binding rules for Stage 2

1. No assignment may be authored without a register entry naming its evidence IDs.
2. Commercial detector output is a **behavioural reference, never mathematical ground truth**. Where Flow42 or TTW
   disagrees with our MBO evidence or an exchange rule, the disagreement is resolved by independent market-event
   evidence and recorded as `CONTRADICTORY` until it is.
3. Every `spec.md` carries `## Provenance` (register IDs) and `## Boundaries` (`[EXCHANGE]` `[VENDOR]` `[OWNER]`
   `[EMPIRICAL]` `[HYPOTHESIS]`).
4. Requirements traceability is maintained: assignment → commercial behaviour → DR100 requirement → proposed
   improvement. An assignment that improves on a commercial detector must say what specifically it adds.
5. Do not repeat a completed investigation. If evidence is needed, name the specific unresolved question first.
6. Vendor binaries, licensing, authentication and protected REA infrastructure are read-only and untouched.

## Known provenance overclaim patterns (recorded 2026-12-14)

Two repeated Provenance defects were found by independent audits of the Stage-3/4 tasks. Both are
closed at the source here, so no task may repeat them and no reviewer needs to re-derive them:

1. **Citing E03 for integer-cent arithmetic.** `label_outcomes.py` uses float ticks
   (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`), no cents and no calendar-spread handling. Integer
   cents, the 5000-cent point value and the 1250/250 tick split are a campaign `[OWNER]` rule.
   Cite them to `[OWNER]` / `[EXCHANGE]`, never to E03.
2. **Citing a `Qnn` register row that does not exist.** The Q-table above has rows for **Q01–Q20
   only**. There is no Q21–Q100 row. A task whose domain has no row must say so explicitly in its
   Provenance ("no register row; reuse and gap stated inline") rather than inventing one. Rows for
   Q21–Q100 are bookkeeping that has not been done, and inventing one hides that.

A third pattern, already recorded: naming an invariant does not exercise it. A rule is covered only
when a case fails on an implementation that breaks it.
