# q36 — midnight session mapping, epoch isolation, and authority-aware age filtering

## Objective

The candidate resolves a record by an explicit half-open session window rather than by whichever date label looks
plausible. It must keep sequence epochs separate when a sequence restarts, and it must classify the record kind before
age filtering so that old execution reports and emergency controls remain authoritative.

## Provenance

- No Q36 row exists in `EVIDENCE-REGISTER.md`; the register's Q-table covers Q01–Q20 only. Reuse and gap are stated
  inline here.
- E08 in `EVIDENCE-REGISTER.md` establishes that the recovered event corpus supports event-level identity and order
  attribution; this assignment extends that integrity concern to a synthetic session/calendar map.
- E02 (`/home/joe/DR100/program/ttw/engine/flow_engine.py`) is reused for the point-in-time convention and its
  explicit session profile reset at the RTH boundary. The record/session fields and sequence-epoch contract here are
  owner-defined and are not claimed to be the engine's wire schema.
- E10 is a behavioral reference for reconciliation and reconnect safety. It does not establish a vendor rule for
  trading-date labels, midnight handling, or revision semantics.

## Contract and precedence

The session interval is authoritative: `event_time_ns` is matched to one half-open interval. The record's declared
trading/session dates cannot override that match. `resolved` is sorted by `record_id`; an unmatched record is listed
in `unresolved_record_ids` and does not create or extend any epoch row.
`unresolved_record_ids`, `applied_record_ids`, and `stale_market_record_ids` are also sorted ascending by `record_id`.
Records outside all intervals still enter `applied_record_ids` or `stale_market_record_ids` by kind and age, and unmatched emergency controls and releases still take part in the `(recv_time_ns, record_id)` control evaluation.
The interval encoding is `[start_ns,end_ns)`, so an end point belongs to the next session.

Kind classification precedes age. Only `MARKET_OBSERVATION` can enter `stale_market_record_ids`; an observation is stale
only for age strictly greater than `market_max_age_ns`, so equality remains applied. Every `EXECUTION_REPORT`,
`EMERGENCY_CONTROL`, and `EMERGENCY_RELEASE` is included in `applied_record_ids` regardless of age. Emergency state is
then evaluated from applied control records in `(recv_time_ns, record_id)` order — receipt time ascending and
`record_id` breaking ties — `EMERGENCY_CONTROL` sets `emergency_active=true` and `EMERGENCY_RELEASE` sets it false,
with the last applied control winning. There are no intervals or distributions in the returned value.

Epoch grouping is keyed by both resolved `session_id` and record `sequence_epoch`. A sequence restart therefore makes a
new row even if the session and dates are unchanged, and the same sequence-epoch number used by two different
sessions makes two separate rows. Each row uses integer minimum/maximum sequence and count. Empty records, an empty
session map, or the empty input has empty `resolved`, `unresolved_record_ids`, `applied_record_ids`,
`stale_market_record_ids`, `epochs`, and `emergency_active=false`.

All input kinds are enumerated exactly above. The returned value has no free-form strings; every field is a list, an
integer-valued nested list, or the boolean `emergency_active`. Integers are used for dates, sequence values, and time;
no price or money arithmetic is involved.

## Boundaries

- `[EXCHANGE]` MDP 3.0 sequence integrity is the exchange fact: a per-channel gap is a data-integrity signal. This
  task does not assert an exchange trading-date field, tag layout, or a universal midnight session schedule.
- `[VENDOR]` E10 and the Flow42 matrix are references for reconciliation/session-state engineering only. Vendor-specific
  revision, timestamp, or session-label semantics are not asserted without evidence.
- `[OWNER]` the session windows, declared-date distrust, four record kinds, age threshold, emergency transition rule,
  epoch grouping key, output shape, and exact half-open interval encoding are synthetic fixture semantics.
- `[EMPIRICAL]` E08's measured ID coverage supports the need for identity-aware handling, but no claim is made that the
  captured corpus covers every session boundary or every record kind.
- `[HYPOTHESIS]` None is graded. No claim is made about a commercial detector, predictive signal, or exchange calendar.

## Risk classification

`risk_critical=true`: discarding an old fill can lose a position update, merging two sequence epochs can reconcile the
wrong state, and dropping an emergency control can remove an inhibit. `failsafe_on_stale_or_unknown` covers age and
unresolved records; `position_reconciliation` covers execution application and epoch isolation; `emergency_inhibition`
covers non-dropping and persistence of controls. The cases exercise each with boundary and interaction examples.
