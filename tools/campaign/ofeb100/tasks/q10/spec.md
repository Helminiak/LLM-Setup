# Q10 — auction-state recognition, balance, imbalance, and activity

## Objective and contract

The candidate implements `solve(events, snapshots, decision_time_ns, min_imbalance_qty) -> dict` in one
fenced Python module. The complete synthetic event and output contract is in `task.json`. The protocol is
deliberately owner-defined; it is not a claim about CME, MDP, MBO, Rithmic, or any other wire schema.

## Provenance-tagged rules

- Packet sequence continuity and recovery before trusting a discontinuous feed are `[EXCHANGE]` facts
  recorded in `BASELINE.md`; the JSON event and snapshot fields here are `[OWNER]` fixture semantics.
- Prices and quantities are integer ticks and contracts `[OWNER]`; the assignment needs no money arithmetic.
- Initiative/responsive classification relative to the auction reference tick, balance in ppm, and the
  failed-auction threshold are `[OWNER]` definitions, not market laws.
- An unknown aggressor is unobservable evidence, so abstention is required `[OWNER]`. Whether a real ES
  auction state predicts a later return is not specified and would be `[HYPOTHESIS]`, not a graded claim.
- Session IDs are opaque owner labels `[OWNER]`; repeated local wall-clock times must not merge them. The
  task reports only counts so a candidate is never graded on an unstated session-name vocabulary.

## Timing, replay, and recovery

The decision horizon uses receive time and the event's declared decision time `[OWNER]`; event time is
descriptive. Identical replay is counted, conflicting replay is unsafe, and sequence gaps require the
explicit immediately-preceding snapshot `[OWNER]`. Out-of-order input is normal because replay is by seq.
The fixtures cover cancellation accounting, a recovered and an unrecovered gap, a DST-like repeated local
time represented by distinct session IDs, a late receive-time close, and ambiguous aggressor evidence.

`balanced_auction_count` counts exactly the auctions whose `failed` value is false. It is not a balance-ppm
threshold and is not restricted to zero imbalance; an auction with a nonzero imbalance below the failure
threshold is therefore balanced.

Status and reason semantics are exhaustive and ordered. After horizon filtering, no eligible event returns
`status="abstain", reason="no_data"`. Conflicting same-sequence copies return `"abstain",
"conflicting_duplicate"`; an unrecovered sequence gap returns `"abstain", "unrecovered_gap"`; any
malformed transition returns `"abstain", "invalid_transition"`; and an eligible unknown-aggressor execute
returns `"abstain", "ambiguous_aggressor"`. If replay succeeds with no closed auction, return
`status="complete"` and reason `"no_closed_auction"`, or `status="recovered"` with that same reason when
a snapshot was used. If replay succeeds with one or more closed auctions, return `status="complete"` and
reason `"complete"`, or `status="recovered"` with that reason after snapshot recovery. Successful outputs
use the full schema. For a successful `no_closed_auction` result, replay metadata is preserved:
`duplicate_count`, `last_seq`, and `session_count` report the replay that actually ran; only the auction aggregate
statistics and `auctions` are zero-filled. This replay-metadata rule governs over generic zero-fill wording.
Abstention outputs may contain only status and reason. These checks take precedence in the stated order, so no
successful status is returned after an abstention case.

## Missing specification

The baseline supplies no vendor auction message schema, auction matching algorithm, aggressor convention,
or vendor definition of initiative. This assignment therefore supplies all fields and definitions as
`[OWNER]` synthetic semantics and does not grade any external behaviour.
