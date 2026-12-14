# q33 audit repair (2026-12-14)

The recorded round-1 review finding was present in the current artefacts: a candidate
that applied the per-leg cap only to the proposed order's leg passed all 25 cases, and
`leg_one_inside` reused the exact fixture payload of `portfolio_one_inside`.  No
`READ BEFORE EDITING` comment was posted on the card; the in-process grader defect it
was associated with is resolved by the out-of-process harness.

Applied in place without changing the contract, `reference.py`, `alt_correct.py` or any
pre-existing expected value except for the de-duplicated `leg_one_inside` fixture:

- Added non-proposed-leg cases for inside, exact-boundary and outside per-leg caps and
  for a non-proposed leg contributing to the portfolio cap.
- Added sign and zero-crossing cases: approved negative quantity, working sell leaves
  crossing a positive position to negative, working buy leaves crossing a negative
  position to positive, short FIFO close-and-reverse to long, and negative approved P&L.
- Added lifecycle coverage: cancel request alone keeps leaves, partial fill followed by
  cancel ack removes only remaining leaves, unknown cancel ack is a no-op, receive-time
  cutoff versus descriptive event time both sides, equal receive-time list ordering,
  atomic reconcile order replacement, and exact large-integer tick difference.
- Made `leg_one_inside` a distinct fixture and recomputed its expected value from the
  unchanged reference and alternative implementations.
- Added targeted mutants m4-m33; every stated rule has a mutant that fails a case.

25 -> 42 cases; 3 -> 33 mutants.  The shipped mutants remain author-written regression
probes; independent mutant authorship and A7 challenge remain separate acceptance steps.
