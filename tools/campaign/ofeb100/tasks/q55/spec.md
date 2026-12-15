# Q55 — out-of-order exchange records with authoritative correction

## Objective

Implement a pure reconciliation function for a synthetic exchange-record contract. The contract tests whether one
logical execution is applied once when records arrive out of order, and whether an explicit authoritative correction
replaces the earlier revision. This is an `[OWNER]` fixture interface, not a claim about an undocumented exchange wire
format.

## Provenance

- E08 from `EVIDENCE-REGISTER.md` records MBO capture content only: 73 % of TRADE records carry aggressor and
  passive order IDs, and `execution_start/end` group aggressor orders. It establishes order IDs and grouping
  markers only; it does not establish out-of-order delivery, duplicate retransmission, revision or authoritative
  correction, so none of those semantics is attributed to E08 `[EMPIRICAL]`.
- It uses E10 as a behavioural reference only: the Rithmic bridge evidence covers lifecycle, reconnect and
  reconciliation concerns, but this assignment does not assert that its integer fixture fields are Rithmic wire tags
  `[VENDOR]`.
- The exact-duplicate rule, same-`event_id` grouping, canonical event-time ordering and revision/authority precedence
  are added owner requirements, not copied commercial behaviour `[OWNER]`.
- No Flow42 detector output is used as mathematical ground truth; the q55 problem is record integrity rather than
  market inference `[OWNER]`.

## Boundaries

- The records and fields in this task are a synthetic protocol fixture. They are `[OWNER]` semantics, deliberately
  outside any scored claim about CME MDP, Rithmic, NinjaTrader, or a vendor's private correction tags.
- Integer ticks, integer quantities, integer nanosecond timestamps, and integer signed notional ticks are required
  by the assignment contract `[OWNER]`. No float arithmetic is part of the interface.
- `recv_time_ns` describes arrival and is intentionally non-authoritative `[OWNER]`; `event_time_ns` is the logical
  event timestamp used only for canonical output ordering `[OWNER]`.
- An exact duplicate is a record with every listed field equal to another record `[OWNER]`. A distinct record with
  the same event, revision, and authority is a conflict, not a duplicate `[OWNER]`.
- `authoritative=1` is an explicit owner correction marker `[OWNER]`. It is not a claim that a particular exchange
  publishes this field `[HYPOTHESIS]`.
- The fixture does not identify true stop orders, infer queue position, or estimate market impact; those questions
  are outside this assignment `[HYPOTHESIS]`.
- Output strings are fully enumerated: `state` is `ok` or `abstain`; `reason` is `none` or `conflict`. No other
  string value is accepted on any success, correction, duplicate, or abstention path `[OWNER]`.

## Contract and precedence

The candidate defines `reconcile(records)`. Each input record has integer fields `event_id`, `exchange_seq`,
`revision`, `authoritative` (0 or 1), `side` (1 or -1), `qty`, `price_ticks`, `event_time_ns`, and `recv_time_ns`.

The precedence is: exact duplicate counting first; greatest `revision` second; `authoritative=1` third; same-rank
disagreement last, which produces abstention. Same-rank disagreement is evaluated only among the records left at the
winning revision and winning authority; a disagreement confined to a lower revision does not poison that winner.
Each winning record with `authoritative=1` adds one to `corrections_applied` — a ledger with two authoritative
winners has `corrections_applied=2` — even if it arrived before the older observation. A clean result has
`reason=none`; a same-rank disagreement has `reason=conflict` and no partially applied ledger. Canonical fills are
ordered by `(event_time_ns, event_id)`; equal event times are broken by ascending `event_id`.

## Risk and test intent

This is not marked risk-critical by the campaign validator, but the declared invariants exercise capital-relevant
record integrity: no duplicate execution, authoritative position reconciliation, and fail-safe handling of an
unresolved conflict `[OWNER]`. Positive, negative, boundary, and interaction cases are included. The alternative
implementation is independently structured from the reference `[OWNER]`.
