# q21 audit repair (2026-12-14)

Each round-1 defect was confirmed in the current artefacts by a probe on the
previous five cases before editing; all probes passed 5/5 pre-change.

Applied in place (existing expected values unchanged):

- Non-positive estimate branch now exercised by exact zero and negative estimate
  cases; deleting the branch fails both (`estimate_zero_randomized`,
  `estimate_negative_randomized`). A `< 0` probe fails exact zero. Mutants m4/m13.
- 70% sign-consistency boundary exercised at exact equality (10 sessions, 7
  positive) and below (20 sessions, 13 positive = 65%); 61%, 83% and `<=` probes
  now fail exact equality / 65% cases. Mutants m5/m6/m7.
- Multiple testing exercised at tested_hypotheses_n=2 both unadjusted (fails) and
  adjusted (passes); ignoring bh_adjusted and `>3` threshold probes fail. Mutants
  m8/m9.
- Inclusive interval exercised at low==0, high==0, strict straddle, and failure
  interactions; high-exclusive and straddle-ignoring probes fail. Mutants m10/m11.
- Stale/unknown data supplied via [OWNER] `data_status` (FRESH/STALE/UNKNOWN) in
  the payload and fixtures; non-FRESH fails the screen as
  `STALE_OR_UNKNOWN_DATA`. All failed-screen and stale/unknown cases carry
  `failsafe_on_stale_or_unknown`. Mutants m12/m14.
- Event/session/LOSO boundaries covered with equality and both sides; mutants
  m15/m16/m17.
- Provenance corrected: no Q21 register row; E04 reports BH without gating, so the
  BH gate and stale gate are [OWNER]; E03 float ticks/no cents not reused;
  observational-versus-randomized identification moved out of [ESTABLISHED] to
  [OWNER] synthetic contract. Contract and safety invariant updated to match.
- `alt_correct.py` updated identically; new mutants m4-m17 added.

Not applicable: the contract has no `invalid` return string or invalid-input
condition (valid input is contractually guaranteed, and `task.json`/prompt state
there is no empty interval in valid input); no integer-cent or 1250/250 tick
arithmetic is stated or graded; no register row above Q20 is cited.

5 -> 17 cases; 3 -> 17 mutants.
