# q32 — identify an edge manufactured by sample construction

## Objective

The candidate audits a positive-looking absorption result without deciding whether absorption predicts ES returns.
The stated edge is defective when its sample was conditioned on the future target outcome or when the universe was
defined by end-of-sample survivors. Stale or unknown evidence must fail safe to `ARTEFACT_RISK`. The candidate must
name the construction mechanism and state the redesign that would distinguish an edge from that artefact. A large
positive estimate is not evidence against any defect.

## Provenance

- No Q32 row exists in `EVIDENCE-REGISTER.md`; the register's Q-table covers Q01–Q20 only. Reuse and gap are stated
  inline here.
- E01 identifies Flow.42 absorption and related components as partial/custom comparisons rather than mathematical
  ground truth. It is a behavioral reference only.
- E05 documents a recovered vendor pipeline and its epistemic status, but contains no evidence that a positive
  detector result survives an independent sample-construction audit.
- E03 supplies the owner outcome-labelling context: the entry, horizon, target, stops and costs are fixed before
  evaluating outcomes. It is reused here only for the causal ordering principle. E03 does not define or document
  survivor selection.
- E04 supplies the frozen-definitions and validation separation requirements. E04 does not define or document
  survivor selection. The payload's construction flags, `data_status`, and output vocabulary are `[OWNER]` synthetic
  audit fields; no real marker or holdout record is embedded.
- The absorption predictive edge is `[HYPOTHESIS]`. This assignment grades detection of inferential artefacts, not
  whether the hypothesis is true and not superiority to a commercial detector.

## Contract and precedence

`data_status` is exactly `FRESH`, `STALE`, or `UNKNOWN`. An absent, unrecognized, or non-`FRESH` `data_status` is
stale or unknown information and fails safe first: `STALE_OR_UNKNOWN_DATA` with `ARTEFACT_RISK` and
`REBUILD_FROM_FRESH_COMPLETE_DATA`, never a clean result. An absent or unrecognized `outcome_selection` or `universe`
value is likewise unknown information and returns that same fail-safe result. With `FRESH` data,
`TARGET_HITS_ONLY` is outcome conditioning because the future target was used to choose observations. It wins when
it occurs together with survivor selection. If it is absent, `END_OF_SAMPLE_SURVIVORS` is survivorship bias. Only
`ALL_SIGNALS` combined with `AS_OF_SIGNAL_TIME` and `FRESH` is clean under this contract. A defect maps to
`ARTEFACT_RISK` plus its named distinguishing test; a clean construction maps to `NO_CONSTRUCTION_ARTEFACT` and
`NONE` for both explanatory fields. The integer reported edge is copied only as input context and must not affect
the result. There is no interval or distribution output.

## Boundaries

- `[EXCHANGE]` ES contract economics and market rules are not used; no market-law claim is made.
- `[VENDOR]` Flow42/TTW behavior is cited only through E01/E05 as a reference. No claim of commercial superiority
  or inferiority is made.
- `[ESTABLISHED]` conditioning on future outcomes and fixing definitions before evaluation are standard
  research-integrity requirements reflected in E03/E04. Survivor selection is a standard research-integrity
  requirement, but E03 and E04 do not document it; its treatment here is an `[OWNER]` audit rule.
- `[OWNER]` the construction flags, `data_status`, precedence, integer result field, exact output strings, and
  repair tests are synthetic interface rules.
- `[EMPIRICAL]` All scored payloads are synthetic; no empirical distribution, marker record, or holdout observation
  is supplied or graded. The positive estimate is an input premise only.
- `[HYPOTHESIS]` any positive net excess or predictive value attributed to absorption remains unvalidated until a
  clean construction and independent evaluation establish it.

## Safety invariant

`failsafe_on_stale_or_unknown` means stale or unknown `data_status`, or a construction defect, is reported as
`ARTEFACT_RISK`, never promoted to a clean edge because the supplied estimate is positive. The stale and unknown
fail-safe cases, individual defect cases, clean boundary, and both-defects precedence case exercise it.
