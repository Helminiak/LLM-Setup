# q35 — replay-safe identity and gap reconciliation

## Objective

The candidate reconciles a finite synthetic feed whose delivery order is not sequence order. It must apply one
authoritative higher-revision correction, ignore replayed packets, preserve the final integer value for each identity,
and report an unobserved sequence number without inventing an interpolated record.

## Provenance

- No Q35 row exists in `EVIDENCE-REGISTER.md`; the register's Q-table covers Q01–Q20 only. Reuse and gap are stated
  inline here.
- E08 in `EVIDENCE-REGISTER.md` records that the recovered exporter corpus contains passive/aggressor order IDs and
  supports event attribution at scale. It motivates treating identity and replay handling as explicit state rather
  than trusting arrival order; this assignment does not claim that the corpus supplies a correction wire contract.
- E02 (`/home/joe/DR100/program/ttw/engine/flow_engine.py`) is reused for the point-in-time principle: emitted state
  must be derived from records already observed, while the identity/revision feed contract here is new.
- E10 documents the bridge's reconnect/reconciliation concern. It is a behavioral reference only; no Rithmic field,
  revision rule, or vendor packet layout is asserted here.

## Contract and precedence

`event_id` deduplication is first: a replayed event is counted in `duplicate_count` and has no state effect. For a
new event, the first record retained for an identity is the baseline. Only an authoritative `CORRECTION` may replace
an earlier identity value, and only when its `revision` is strictly greater than the currently retained revision. An
`OBSERVATION` never replaces an already retained identity (it is a first-seen value); a non-authoritative
`CORRECTION` never replaces; a lower or equal revision never replaces. The final state is sorted by integer identity.
`corrections_applied` is the number of final identities retained from an authoritative correction, not the number of
correction packets seen.

The sequence range starts at `start_sequence` and ends at the maximum supplied sequence. An empty record list has an
empty range, `gap_sequences=[]`, and `gap_status=NO_GAP`. A missing sequence is reported exactly as an integer in
`gap_sequences`; no record or value is generated for it. There are no interval or distribution outputs.

All output strings are enumerated: `gap_status` is `NO_GAP` when no integer is absent and `UNRESOLVED_GAP` otherwise.
Input `kind` values are exactly `OBSERVATION` and `CORRECTION`; `identity` and all other numeric fields are integers.

## Boundaries

- `[EXCHANGE]` MDP 3.0 per-channel sequence continuity and the meaning of a missed packet are the only exchange-level
  fact used by analogy. The exact tag layout is not part of this scored interface.
- `[VENDOR]` E10 bridge evidence is cited only as an engineering reconciliation reference. Vendor-specific revision
  semantics and packet names are unknown and deliberately not asserted.
- `[OWNER]` `event_id`, `identity`, `revision`, `authoritative`, the two `kind` values, the sequence range, and every
  returned field are a synthetic owner fixture contract.
- `[EMPIRICAL]` E08's recorded ID coverage establishes that identity-aware attribution is feasible in the recovered
  corpus; it does not establish a universal feed completeness rate.
- `[HYPOTHESIS]` None is graded. No claim is made about predictive value, queue position, or commercial detector quality.

## Risk classification

`risk_critical=true` because double-applying a replayed execution-like record can create a bad position, and retaining
the wrong revision can misstate reconciled state. `no_duplicate_execution` protects event replay idempotence;
`position_reconciliation` protects authoritative final state. The fixtures include positive, negative, boundary, and
interaction cases for both invariants.
