# q32 — identify an edge manufactured by sample construction

## Objective

The candidate audits a positive-looking absorption result without deciding whether absorption predicts ES returns.
The stated edge is defective when its sample was conditioned on the future target outcome or when the universe was
defined by end-of-sample survivors. The candidate must name the construction mechanism and state the redesign that
would distinguish an edge from that artefact. A large positive estimate is not evidence against either defect.

## Provenance

- E01 identifies Flow.42 absorption and related components as partial/custom comparisons rather than mathematical
  ground truth. It is a behavioral reference only.
- E05 documents a recovered vendor pipeline and its epistemic status, but contains no evidence that a positive
  detector result survives an independent sample-construction audit.
- E03 supplies the owner outcome-labelling context: the entry, horizon, target, stops and costs are fixed before
  evaluating outcomes. It is reused here only for the causal ordering principle.
- E04 supplies the frozen-definitions and validation separation requirements. The payload's construction flags and
  output vocabulary are `[OWNER]` synthetic audit fields; no real marker or holdout record is embedded.
- The absorption predictive edge is `[HYPOTHESIS]`. This assignment grades detection of inferential artefacts, not
  whether the hypothesis is true and not superiority to a commercial detector.

## Contract and precedence

`TARGET_HITS_ONLY` is outcome conditioning because the future target was used to choose observations. It wins when
it occurs together with survivor selection. If it is absent, `END_OF_SAMPLE_SURVIVORS` is survivorship bias. Only
`ALL_SIGNALS` combined with `AS_OF_SIGNAL_TIME` is clean under this contract. A defect maps to
`ARTEFACT_RISK` plus its named distinguishing test; a clean construction maps to `NO_CONSTRUCTION_ARTEFACT` and
`NONE` for both explanatory fields. The integer reported edge is copied only as input context and must not affect
the result. There is no interval or distribution output.

## Boundaries

- `[EXCHANGE]` ES contract economics and market rules are not used; no market-law claim is made.
- `[VENDOR]` Flow42/TTW behavior is cited only through E01/E05 as a reference. No claim of commercial superiority
  or inferiority is made.
- `[ESTABLISHED]` conditioning on future outcomes, survivor selection, and fixing definitions before evaluation
  are standard research-integrity requirements reflected in E03/E04.
- `[OWNER]` the two construction flags, precedence, integer result field, exact output strings, and repair tests are
  synthetic interface rules.
- `[HYPOTHESIS]` any positive net excess or predictive value attributed to absorption remains unvalidated until a
  clean construction and independent evaluation establish it.

## Safety invariant

`failsafe_on_stale_or_unknown` means a construction defect is reported as `ARTEFACT_RISK`, never promoted to a clean
edge because the supplied estimate is positive. The individual defect cases, clean boundary, and both-defects
precedence case exercise it.
