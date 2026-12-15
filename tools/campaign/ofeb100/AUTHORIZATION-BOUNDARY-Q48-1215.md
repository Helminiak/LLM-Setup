# Q48 authorization-boundary discrepancy (2026-12-15)

Status: recorded separately pending owner-authorized disposition. Artifact and evidence are preserved unchanged; no revert, reclassification, acceptance or corrective rerun has been performed.

## Discrepancy

Owner-authorized package `tools/campaign/ofeb100/coverage-packages-1215/q48.json` (at source commit `b047fe2803934bc5d34a384b4e10ef9c62e81958`) listed:

- `allowed_paths`: `cases.json`, `fixtures/`, `PROBES.json`, `mutants/`, `CITATIONS.json`, `RECEIPT.md`
- `frozen_paths`: `reference.py`, `grader.py`, `spec.md`

The executed coverage batch modified `tools/campaign/ofeb100/tasks/q48/alt_correct.py` in commit `ddaa4b3063174df601bb374ba1ec169f62cdab3f`, outside `allowed_paths` and outside `frozen_paths`:

```
-    if p["qty"] < 1 or p["max_age"] < 0 or p["baseline_spread_ticks"] < 1:
+    if type(p["qty"]) is not int or p["qty"] < 1 or p["max_age"] < 0 or p["baseline_spread_ticks"] < 1:
```

The worker disclosed this and cited finding `q48-03` in the package, whose documented fix says:

"alternatively keep the clause and add a fixture with qty true expecting invalid/zeros ... and add the type check to alt_correct.py."

The written fix criterion explicitly named `alt_correct.py`, but the package's `allowed_paths` omitted it. This is an authorization-boundary discrepancy in the package/work order, not an unrecorded acceptance. `reference.py`, `grader.py` and `spec.md` were not modified.

## Preserved evidence

- Commit: `ddaa4b3063174df601bb374ba1ec169f62cdab3f` (not reverted)
- `alt_correct.py` sha256: `66b0f258956d9cf424478f33491ff1802f6936aa08c58ab2a3a1b28263f29027`
- `reference.py` sha256: `39d3fa60b47393d64f8754578b609987d7f9e3a991d10105551cd402dd21814d`
- `grader.py` sha256: `3ebcbfaa9030c423c65f6a4687e27deeac18ca2dfd55a0b6f0de7e686b0ef26f`
- `spec.md` sha256: `fef026a70d756595f1c7b649ec5136f70bb592b501fbeff3fb1dda7e8e0af34c`
- Package sha256 and full manifest: `dispute-packet-1215-EVIDENCE.json` (`q48_boundary`)
- Latest first-line result for q48: `RETURN_WITH_CORRECTION`, 5 findings (`/home/joe/.local/state/ofeb100/firstline/t_f521e2ca.json`), so the revision is not accepted in any event.

## Authorized disposition required

Owner to choose, explicitly: (1) retain the one-line `alt_correct.py` change as a narrow authorized package-boundary correction; (2) revert `alt_correct.py` together with the dependent q48-03 fixture/case/mutant/probe as a single unit; or (3) leave the artifact unchanged and parked. No disposition is implied by this record.
