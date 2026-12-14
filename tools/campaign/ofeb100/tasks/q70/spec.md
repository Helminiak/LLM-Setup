# Q70 — Look-ahead introduced by a data revision

[HYPOTHESIS] A backtest replays decisions over records that a vendor later corrects. A revision that is published only after a decision time was not knowable at that decision, so using the revised value for the earlier decision is look-ahead. Reconstruct the point-in-time value each decision could have known from the record and revision ledger, and flag any claimed decision that uses a later revision or a record that did not yet exist.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `reconstruct(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `reconstruct` twice on fresh copies of each input in one process and compares both calls.

[OWNER] Input is a dict with the following keys. All numbers are integers. Lists may be unordered.

- `leg` is `"outright"` or `"calendar_spread"`; any other value is unknown.
- `records` is a list of `[record_id, event_time, original_ticks]`. `record_id` is a positive unique integer, `event_time >= 0` is the integer time the observation exists, and `original_ticks` is the signed integer value the vendor first published for the record. Records may be empty.
- `revisions` is a list of `[rev_id, record_id, revised_ticks, published_at]`. `rev_id` is a positive unique integer, `record_id` names a record, `revised_ticks` is the signed integer replacement value, and `published_at >= 0` is the integer time the correction became known to the market. For any one record, two revisions may not share the same `published_at`. Revisions may be empty.
- `decisions` is a list of `[decision_id, t, record_id, claimed_ticks]`. `decision_id` is a positive unique integer, `t >= 0` is the integer decision time, `record_id` names a record, and `claimed_ticks` is the signed integer value the backtest claims the decision used. Decisions may be empty.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. Convert a tick value to cents with `tick_cents` for `leg`: outright 1250, calendar_spread 250.

[OWNER] Revision causality. For a decision at time `t` on a record `record_id`, the point-in-time value is the latest revision of that record whose `published_at` is at or before `t` (greatest `published_at` among those with `published_at <= t`), or `original_ticks` if no revision of that record is published at or before `t`. A revision with `published_at > t` is not knowable at `t` and must never influence that decision's point-in-time value. A revision with `published_at == t` is knowable at `t` and is admissible. If the record's `event_time > t`, the observation did not yet exist at the decision time: report `pit_ticks = 0` and verdict `"lookahead"`.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "assigned": list, "pit_total_ticks": int, "claimed_total_ticks": int, "lookahead_count": int, "discrepancy_ticks": int, "discrepancy_cents": int, "pit_total_cents": int, "claimed_total_cents": int}`. For each early return, every integer field is 0 and `assigned` is empty.

1. If any `record_id <= 0`, any `rev_id <= 0`, any `decision_id <= 0`, any `event_time < 0`, any `published_at < 0`, any decision `t < 0`, any duplicate `record_id`, any duplicate `rev_id`, any duplicate `decision_id`, or two revisions of the same record share the same `published_at`, return status `"invalid"`.
2. If `leg` is neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"`.
3. If any revision or any decision names a `record_id` that is not in `records`, return status `"unknown_record"`.

[OWNER] Otherwise every decision is evaluated and gets a verdict:

- `"lookahead"` if its record has `event_time > t`, or if `claimed_ticks` differs from the point-in-time value and equals the `revised_ticks` of any revision of that record with `published_at > t`.
- `"ok"` if `claimed_ticks` equals the point-in-time value computed above and the record existed at `t`.
- `"stale"` if `claimed_ticks` differs from the point-in-time value and matches the `revised_ticks` of a revision published at or before `t` that is not the latest known revision (a superseded value). A claim matching both a future revision and a superseded known revision is classified `"lookahead"` because `"lookahead"` takes precedence over `"stale"`.
- `"wrong"` otherwise.

[OWNER] `assigned` is `[[decision_id, pit_ticks, verdict], ...]`: one entry for every decision, ascending by `decision_id`. `pit_ticks` is the point-in-time value for that decision (0 for the future-record `"lookahead"` case above). No decision is dropped and none appears twice.

[OWNER] `pit_total_ticks` is the sum of `pit_ticks` over all decisions, each decision counted once; `claimed_total_ticks` is the sum of `claimed_ticks` over all decisions; `lookahead_count` is the number of decisions with verdict `"lookahead"`; `discrepancy_ticks = claimed_total_ticks - pit_total_ticks`; `pit_total_cents = pit_total_ticks * tick_cents`; `claimed_total_cents = claimed_total_ticks * tick_cents`; `discrepancy_cents = discrepancy_ticks * tick_cents`.

[OWNER] `status` takes only `"invalid"`, `"unknown_leg"`, `"unknown_record"`, `"lookahead"`, `"value_mismatch"`, `"ok"`, with the precedence of the numbered rules above and then: if any decision's verdict is `"lookahead"` the status is `"lookahead"`; else if any decision's verdict is `"stale"` or `"wrong"` the status is `"value_mismatch"`; else `"ok"`. The result is independent of the order of `records`, `revisions` and `decisions` in the input. Using a revision that was only published after the decision time is never accepted as `"ok"`: it produces verdict and status `"lookahead"`.

## Provenance

[OWNER] Q70 builds on the existing register without inventing a vendor revision protocol. The register's assignment table has rows for Q01–Q20 only; there is no Q70 row, so reuse and gap are stated inline here. Reused directly: E02 `flow_engine.py` — every observation is stamped on the causal clock that produced it and is evaluated point-in-time, reused here as the rule that only information available at decision time may enter that decision. E03 `label_outcomes.py` is cited only for its outcome-labelling cost/tick context; its prices and costs are float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and it contains no integer-cent accounting and no calendar-spread handling, so E03 is not cited for cents. Integer ticks and cents, exact integer arithmetic with no float accumulation, the 5000-cent point value and the 1250/250 tick split are a campaign [OWNER] rule (with the ES tick values [EXCHANGE] from BASELINE.md), not an E03 capability. E04 `aggregate.py` — causal definitions are fixed before evaluation and the freeze/validation separation, reused as the rule that a later correction cannot rewrite an earlier decision. No contribution is drawn from E01/E05 Flow.42 or E06 Flow.42 REA: those dossiers describe absorption, auction and structure components, not data-revision causality, and no such component is asserted here. The register contains no verified commercial vendor correction protocol in E01–E10; no vendor revision protocol is asserted, and the gap is stated here rather than presented as recorded vendor evidence.

[OWNER] Added here, and owned by this task rather than presented as market behaviour: the synthetic record/revision/decision ledger contract, the point-in-time rule choosing the latest revision with `published_at <= t`, the rule that `published_at == t` is knowable and `published_at > t` is not, the future-record lookahead rule, the closed status and verdict vocabularies with explicit precedence, the distinction between a future revision (`lookahead`), a superseded known revision (`stale`) and an unrelated value (`wrong`), and the exact discrepancy arithmetic. The exercise does not fit a vendor correction process, classify corporate actions, measure revision frequency, or reproduce any vendor's point-in-time database.

## Boundaries

[OWNER] All packets, records, revisions, decisions, times and tick values are synthetic. No real licensed market data, vendor correction feed, marker corpus, discovery or holdout records are used. This task controls no orders or capital.
[EXCHANGE] ES point value, outright minimum tick and calendar-spread minimum tick follow the CME ES contract specification recorded in BASELINE.md; the tick-to-cent factors 5000 (point), 1250 (outright) and 250 (calendar spread) are derived from that table. No exchange rule about data revisions, correction publication or point-in-time market data is asserted.
[VENDOR] No commercial point-in-time database, vendor correction protocol, Flow.42 component, TTW detector or Bookmap behaviour is asserted or approximated. The register has no entry recording a verified vendor revision protocol (and no Q70 row); the synthetic contract states that gap itself rather than claiming the register records such an entry. No equivalence or superiority claim is made.
[EMPIRICAL] No measured revision rate, correction lag, latency distribution or prevalence of look-ahead in any backtest is supplied; `published_at` and `t` are per-packet inputs, not calibrated constants.
[HYPOTHESIS] That a record has one original value and a sequence of value-only corrections announced at `published_at`, that a decision's knowable value is the latest correction published at or before its decision time, and that a correction published after a decision time is the mechanism by which backtest look-ahead arises are unvalidated premises of this synthetic exercise; the task grades only faithful point-in-time reconstruction and rejection of a claim that uses a later correction.
