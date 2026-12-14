# Q56 — Session boundaries and clock skew without silently dropping reports

[HYPOTHESIS] Two venue sources stamp the same executions on different clocks, and a session label captured at the source is not reliable at a boundary. Correct every report to exchange time, assign it to the session that owns that time, and account for every input report explicitly instead of dropping those that do not fit.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `reconcile(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `reconcile` twice on fresh copies of each input in one process and compares both calls.

[OWNER] Input is a dict with the following keys. All numbers are integers. Lists may be unordered. Times are seconds. Report IDs, session numbers, quantities and prices are positive integers.

- `leg` is `"outright"` or `"calendar_spread"`; any other value is unknown.
- `offset` is the feed clock minus the exchange clock in seconds and may be negative.
- `skew_limit` is the largest absolute offset accepted, non-negative.
- `sessions` is the authoritative exchange-clock session table of `[session_id, start, end]`. `start < end`, and the half-open interval `start <= t < end` owns its times. Session IDs are unique and positive. Windows are disjoint but may be adjacent.
- `reports` is a list of `[id, source, t, vendor_session, qty, px]`. IDs are unique. `source` is `"exchange"` or `"feed"`. `t` is a timestamp on the clock named by `source`. `vendor_session` is the session label the source stamped on the report and may be wrong. `qty` is filled quantity in contracts and `px` is the fill price in integer ticks.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. Convert a tick value to cents with `tick_cents` for `leg`: outright 1250, calendar_spread 250.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "used": list, "reassigned": list, "unmapped": list, "cents": int}`. For each early return `used`, `reassigned` and `unmapped` are empty and `cents` is 0.

1. If `skew_limit < 0`, or `sessions` is empty, or any window has `start >= end`, a repeated session ID, or overlaps another window after sorting by `start`, return status `"invalid"`.
2. If `leg` is neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"`.
3. If `abs(offset) > skew_limit`, return status `"skew_exceeded"`. Equality `abs(offset) == skew_limit` is accepted.
4. For each report independently compute its exchange time `tc`: `tc = t` when `source` is `"exchange"`, and `tc = t - offset` when `source` is `"feed"`. Exchange-source timestamps are authoritative and are never shifted. No report is filtered by age or arrival order: every report is a report of an execution and is accounted for.
5. Find the session whose half-open window contains `tc` (`start <= tc < end`). Because windows are disjoint at most one can match.
   - If none matches, the report is unmapped: append `[id, reason]` to `unmapped`, where `reason` is `"before_open"` if `tc` is strictly before the earliest start, `"after_close"` if `tc` is at or after the latest end, otherwise `"gap"`. It is never omitted from the output and contributes nothing to `cents`.
   - If a session matches and its ID equals `vendor_session`, append `id` to `used`.
   - If a session matches and its ID differs from `vendor_session`, append `[id, vendor_session, assigned_session]` to `reassigned`.
   - Every mapped report, whether used or reassigned, adds `qty * px * tick_cents` to `cents`.
6. Order the output lists: `used` ascending by report ID; `reassigned` and `unmapped` ascending by their report ID. `status` is `"partial"` if `unmapped` is non-empty, otherwise `"ok"`. The result is independent of the order of reports and sessions in the input.

[OWNER] `status` takes only `"invalid"`, `"unknown_leg"`, `"skew_exceeded"`, `"ok"`, `"partial"`; unmapped `reason` takes only `"before_open"`, `"after_close"`, `"gap"`. Precedence among early returns is `invalid`, then `unknown_leg`, then `skew_exceeded`. Every input report appears in exactly one of `used`, `reassigned` or `unmapped`, so `len(used) + len(reassigned) + len(unmapped)` equals `len(reports)` on every non-early return.

## Provenance

[OWNER] Q56 register entry — E10 `rithmic-nt8-bridge` records execution-report lifecycle and reconnect reconciliation, and the Stage 2 acceptance standard A4 (staleness never outranks authority) supplies the governing rule reused here: an execution report is always applied and is never discarded because of age or a filter. E04 `aggregate.py` establishes the session as the reporting block, so a report must be assigned to a session before any per-session use. E02 `flow_engine.py` stamps each observation on the causal clock it arrived under, and E03 `label_outcomes.py` labels outcomes per session; both are reused only as the discipline that a timestamp belongs to the clock that produced it.

[OWNER] Added here are the synthetic two-source clock contract, the half-open exchange session table, the explicit offset limit, the three unmapped reasons, the vendor-label reassignment witness, exact integer tick-to-cent valuation, output ordering, and the accounting rule that used plus reassigned plus unmapped equals the input report count. The exercise does not reconstruct Rithmic wire messages, regenerate session statistics, align clocks across a real feed, or tune a skew threshold.

## Boundaries

[OWNER] All packets, offsets, clocks, session windows and reports are synthetic. No real licensed market data, marker corpus, discovery or holdout records are used. This task controls no orders or capital.
[EXCHANGE] ES point value, outright minimum tick and calendar-spread minimum tick follow the CME ES contract specification recorded in BASELINE.md. The session table is a synthetic owner-owned set of windows; no CME Globex session schedule or exchange timestamp protocol is asserted.
[VENDOR] No commercial clock, feed or session-label behaviour is asserted. E10 is a principle reference only; no detector equivalence or superiority is claimed.
[EMPIRICAL] No measured clock-skew distribution, drift or boundary-error rate is supplied.
[HYPOTHESIS] That a feed clock differs from the exchange clock by one constant offset and that a source session label can be wrong at a boundary are unvalidated premises of this synthetic exercise.
