# q41 corrective probes

Latest cumulative audit defects (card t_a74ff0e5, 2026-12-14 13:10) and their executed
falsification counts. Each violating implementation is a permanent mutant under `mutants/`.

| Defect | Violating implementation | Before | After | Discriminating case |
|---|---|---|---|---|
| No case revokes prior qualification when the same ID later shows a larger peak | `mutants/m13.py` (latches first-crossing qualification) | before: 0/37 cases (0/74 assertions) | after: 1/38 cases (2/76 assertions) | `revoked_peak_qualification` |
| `unknown_bust_target` used target 99 at seq 10 despite the earlier-TRADE requirement; candidate prompt omitted the ignore rule | `mutants/m14.py` (clears epoch on BUST targeting a TRADE from an earlier epoch) | before: 0/37 cases (0/74 assertions) | after: 1/38 cases (2/76 assertions) | `unknown_bust_target` |

## Detail

1. **Qualification revocation** — reference recomputes each ID's qualification against the
   per-ID maximum `before` over all surviving trades. `revoked_peak_qualification` has BID id 1
   cross `volume >= 30 and volume >= 4 * peak` at seq 5 (V=40, peak=10), then a seq 6 trade
   raises the peak to 40 (V=50, 50 < 160), revoking qualification. Expected: `NONE`,
   `bid=[50,50,0]`, `ask=[40,30,1]`. A latching implementation (m13) reports BID `[50,50,1]`.
   Before the case was added m13 passed all 37 existing cases; after it fails
   `revoked_peak_qualification` (calls 1 and 2).

2. **Unknown BUST target / prompt omission** — `unknown_bust_target` now uses a BUST at seq 11
   with `target: 2`, which is an earlier TRADE sequence from the pre-RESET epoch and is not
   surviving in the current epoch, so it must be ignored. Both `spec.md` and the candidate
   prompt in `task.json` now states: a BUST whose target is a surviving TRADE in this epoch
   removes that observation; any other BUST, including a repeated BUST of an already removed
   target, is ignored. m14 clears the epoch when a BUST targets an earlier-epoch TRADE; it
   passed all 37 pre-fix cases and fails `unknown_bust_target` after the fix (calls 1 and 2).

Counts were obtained by running `grader.py` (via `protocol.check`) against each violating
implementation on the pre-fix 37-case fixture set and on the corrected 38-case set.
`python3 tools/campaign/ofeb100/validate_assignment.py q41` prints `VALIDATED`.
