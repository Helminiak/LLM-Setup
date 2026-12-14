# Q86 — Timestamp discipline across systems

[HYPOTHESIS] A regulatory audit must reconstruct a single timeline of events observed on several unsynchronised system clocks. Each clock's offset from the reference clock is estimated only from timestamp-exchange samples, and a sample whose round-trip delay, offset, or age violates the stated bounds may not be used to place events. Events must not be silently dropped because of age, and an event whose clock or sequence cannot be trusted must be marked rejected with a stated reason rather than coerced onto the timeline. A wrong sign or a rounding error in clock-offset estimation changes the reconstructed order and is an audit defect.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `audit(packet)`. Use integer arithmetic only, in integer nanoseconds: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `audit` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with keys `audit_at_ns`, `max_offset_ns`, `max_delay_ns`, `max_age_ns`, `systems`, `events`, `links`. All numbers are integers and all timestamps are integer nanoseconds. Input lists are unordered unless noted; the result must be independent of the order of `systems`, `samples`, `events` and `links`.

- `audit_at_ns` is the reference assessment time, integer `>= 0`.
- `max_offset_ns`, `max_delay_ns` and `max_age_ns` are non-negative integer bounds.
- `systems` is a list of `[name, samples]` with `name` a non-empty string unique in `systems`. `samples` is a non-empty list of timestamp-exchange samples `[seq, t1_ref_ns, t2_local_ns, t3_local_ns, t4_ref_ns]`: `seq` a positive integer unique within the system; `t1_ref_ns` and `t4_ref_ns` are reference-clock send and receive times with `t1_ref_ns >= 0`, `t4_ref_ns >= 0`, `t1_ref_ns <= t4_ref_ns <= audit_at_ns`; `t2_local_ns` and `t3_local_ns` are the local-clock receive and send times with `t2_local_ns <= t3_local_ns`.
- `events` is a list of `[event_id, system, local_ns, kind]`: `event_id` a positive integer unique within `events`; `system` a string; `local_ns` an integer on that system's local clock; `kind` one of `"submit"`, `"ack"`, `"fill"`, `"cancel"`.
- `links` is a list of `[from_event_id, to_event_id]` with positive integer endpoints that are distinct and both exist in `events`.

[OWNER] Apply these rules.

1. **Invalid inputs.** If any condition in this list holds, return exactly
   `{"status": "invalid", "reason": "invalid", "admitted_count": 0, "rejected_count": 0, "earliest_canonical_ns": 0, "latest_canonical_ns": 0, "timeline": [], "systems": [], "events": [], "links": []}`
   and do not raise. The conditions are:
   1. the packet is not a dict;
   2. any of the seven required keys is missing;
   3. `audit_at_ns` is not an integer or is `< 0`;
   4. `max_offset_ns` is not an integer or is `< 0`;
   5. `max_delay_ns` is not an integer or is `< 0`;
   6. `max_age_ns` is not an integer or is `< 0`;
   7. `systems` is not a list;
   8. a system entry is not a two-element `[name, samples]` list;
   9. a system name is not a non-empty string;
   10. two systems share a name;
   11. `samples` is not a non-empty list;
   12. a sample is not a five-element `[seq, t1_ref_ns, t2_local_ns, t3_local_ns, t4_ref_ns]` list;
   13. a sample `seq` is not an integer `> 0`;
   14. a sample `seq` repeats within one system;
   15. one of the four sample timestamp fields is not an integer;
   16. `t1_ref_ns < 0` or `t4_ref_ns < 0`;
   17. `t1_ref_ns > t4_ref_ns`;
   18. `t2_local_ns > t3_local_ns`;
   19. `t4_ref_ns > audit_at_ns`;
   20. `events` is not a list;
   21. an event is not a four-element `[event_id, system, local_ns, kind]` list;
   22. an `event_id` is not an integer `> 0`;
   23. an `event_id` repeats;
   24. an event `system` is not a string;
   25. an event `local_ns` is not an integer;
   26. an event `kind` is not one of `"submit"`, `"ack"`, `"fill"`, `"cancel"`;
   27. `links` is not a list;
   28. a link is not a two-element `[from_event_id, to_event_id]` list;
   29. a link endpoint is not an integer `> 0`;
   30. a link has equal endpoints;
   31. a link endpoint is not an existing event id.
   Booleans are not integers. Unknown system names in `events` are not invalid; they are rejected per rule 4.

2. **Clock sample evaluation.** For each system, order its samples by ascending `seq` and evaluate each sample in that order, stopping at the first usable sample. For a sample compute exactly:
   - `delay_ns = (t4_ref_ns - t1_ref_ns) - (t3_local_ns - t2_local_ns)`;
   - `age_ns = audit_at_ns - t4_ref_ns`;
   - `offset_num = (t2_local_ns - t1_ref_ns) + (t3_local_ns - t4_ref_ns)`;
   - `offset_ns = offset_num // 2`, where `//` is floor division (round toward negative infinity; e.g. `-1 // 2 == -1`).
   A sample is unusable with the first failing reason in this precedence: `"stale_sample"` when `age_ns > max_age_ns` (equality is admissible); else `"negative_delay"` when `delay_ns < 0`; else `"delay_exceeded"` when `delay_ns > max_delay_ns` (equality is admissible); else `"offset_exceeded"` when `abs(offset_ns) > max_offset_ns` (equality is admissible). Otherwise it is usable.
   The first usable sample by ascending `seq` is the system's calibration, with its `sync_seq`, `offset_ns` and `delay_ns`. If no sample is usable, the system is unsynchronised and its reason is the failing reason of the sample with the lowest `seq`.
   A system row is `{"system": name, "sync_seq": int, "offset_ns": int, "delay_ns": int, "sync_status": "synchronized"|"unsynchronized", "reason": str}`: synchronized rows have reason `"ok"` and the chosen sample's values; unsynchronised rows have `sync_seq`, `offset_ns`, `delay_ns` all `0` and the system's failing reason. Rows are ordered by ascending system name.

3. **Canonical timestamps and event classification.** Order events by ascending `event_id`. For each declared system, its events in that order must have non-decreasing `local_ns`; compare each event with the immediately preceding event of the same declared system, whether or not that preceding event was admitted. Classify each event with the first matching rule:
   - system name not declared in `systems` → disposition `"rejected"`, reason `"unknown_system"`, `canonical_ns` 0;
   - system declared but unsynchronised → disposition `"rejected"`, reason `"unsynchronized"`, `canonical_ns` 0;
   - `local_ns` is less than the preceding event's `local_ns` for that declared system → disposition `"rejected"`, reason `"local_clock_regression"`, `canonical_ns` 0;
   - otherwise → disposition `"admitted"`, reason `"ok"`, `canonical_ns = local_ns - offset_ns` (the system offset is subtracted from the local time; a positive offset means the system is ahead of the reference clock, so it yields an earlier canonical time).
   Event age is never a reason to reject or discard an event; only clock synchronisation and local-clock monotonicity are. An event row is `{"event_id": int, "system": str, "canonical_ns": int, "disposition": "admitted"|"rejected", "reason": str}` with `canonical_ns` 0 on every rejected event. Rows are ordered by ascending `event_id`.

4. **Timeline and range.** `timeline` lists the `event_id`s of admitted events ordered by ascending `canonical_ns`, ties broken by ascending `event_id`. `admitted_count` and `rejected_count` count event rows by disposition. `earliest_canonical_ns` and `latest_canonical_ns` are the minimum and maximum `canonical_ns` among admitted events (signed integers; they may be negative); when there are no admitted events both are `0` and `timeline` is `[]`.

5. **Links.** Evaluate links ordered by ascending `(from_event_id, to_event_id)`. If either endpoint is a rejected event, the link is `{"from": int, "to": int, "latency_ns": 0, "status": "unresolved"}`. Otherwise `latency_ns = canonical_ns(to) - canonical_ns(from)` (signed) and `status` is `"ok"` when `latency_ns >= 0` (including zero) and `"causal_inversion"` when `latency_ns < 0`.

[OWNER] On success return exactly `{"status": "audited", "reason": "ok", "admitted_count": int, "rejected_count": int, "earliest_canonical_ns": int, "latest_canonical_ns": int, "timeline": [int], "systems": [system rows], "events": [event rows], "links": [link rows]}`.
`status` takes only `"audited"` or `"invalid"`; top-level `reason` only `"ok"` or `"invalid"`; `sync_status` only `"synchronized"` or `"unsynchronized"`; system `reason` only `"ok"`, `"stale_sample"`, `"negative_delay"`, `"delay_exceeded"`, `"offset_exceeded"`; event `disposition` only `"admitted"` or `"rejected"`; event `reason` only `"ok"`, `"unknown_system"`, `"unsynchronized"`, `"local_clock_regression"`; link `status` only `"ok"`, `"causal_inversion"`, `"unresolved"`.

## Provenance

[OWNER] No evidence-register Q-row exists for Q86: the register's assignment table has rows for Q01–Q20 only, so no Q86 row is invented; reuse and gap are stated inline here. Reused directly: E02 `flow_engine.py` supplies the causal-clock / sequence discipline (records are ordered on the clock that produced them and state is reconstructed from a recorded stream; here per-system sample `seq` and event `event_id` establish deterministic local order). E10 Rithmic bridge (`/home/joe/repos/rithmic-nt8-bridge`) supplies the concern that timestamps from one component cannot be trusted as ordering across components without reconciliation; its wire semantics are not reproduced. E04 `aggregate.py` supplies the requirement that a defined universe is accounted for rather than silently dropped; used here as the rule that rejected events remain enumerated with a reason rather than disappearing, and that sample age is only a market-observation filter (here clock-calibration observation) never an event filter. E08 Bookmap exporter evidence establishes that execution records exist and can be replayed, but no capture field or format is asserted here. E01/E05 Flow.42 and theory-of-operation material are not used as an oracle. E03 `label_outcomes.py` is not cited for any arithmetic: this task uses integer nanoseconds throughout and has no cents or float-tick computation; integer arithmetic is an `[OWNER]` rule of this task. No commercial equivalence or superiority claim is made.

[OWNER] Added here and owned by this task rather than presented as vendor or exchange behaviour: the synthetic packet contract, the four-field timestamp-exchange sample and the exact integer offset/delay estimators with floor division, the four sample rejection reasons with their precedence, lowest-seq calibration selection, the canonical-time rule, the three event rejection reasons with their precedence, the non-decreasing local-clock rule, the deterministic timeline tie-break, the signed link-latency classification, and the closed status/reason vocabularies. This does not implement any real PTP/NTP framing, Rithmic wire timing, exchange gateway timestamping or regulatory clock-synchronisation standard.

## Boundaries

[OWNER] All packets, systems, samples, events, links and timestamps are synthetic integer nanoseconds. No real account, order, licensed market data, absorption marker corpus, discovery or holdout records are used. This audit exercise controls no orders or capital.
[EXCHANGE] No exchange rule about gateway timestamping, clock synchronisation or message timing is asserted. ES contract economics are not used by this task.
[VENDOR] The Rithmic bridge is cited only for the cross-component reconciliation concern (E10); its actual acknowledge, replay and timestamp semantics are unverified and outside the scored interface. Flow.42, TTW and Bookmap behaviour is not asserted or approximated, and no equivalence or superiority claim is made.
[EMPIRICAL] No measured clock-offset distribution, network delay, sample rate or drift is supplied; `max_offset_ns`, `max_delay_ns` and `max_age_ns` are per-packet inputs, not calibrated constants.
[HYPOTHESIS] That cross-system timestamps require bounded-delay exchange samples, that the first usable calibration by sequence is authoritative for a recording, that offset rounding must be floor division, that local clocks are non-decreasing in event-id order, and that zero latency is admissible while any negative latency is a causal inversion are unvalidated premises of this synthetic exercise; the task grades only faithful application of these stated rules, not the behaviour of any live venue or vendor system.
