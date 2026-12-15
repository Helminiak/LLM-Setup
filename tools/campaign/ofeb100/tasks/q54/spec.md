# Q54 — Implementation shortfall attribution across arrival, impact and timing

[HYPOTHESIS] Attributing a parent order's implementation shortfall to arrival, impact and timing separates delay before the venue from execution slippage and unfilled opportunity. Attribute realised shortfall on a synthetic ES execution packet so the three components partition the shortfall exactly and an overlapping phase classification is rejected rather than double counted.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining attribute(packet). Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls attribute twice on fresh copies of each input in one process and compares both calls.

[OWNER] Input is a dict with the following keys. All numbers are integers. Prices are integer ticks, positive. Times are integer seconds on one clock. Lists may be unordered.

- `leg` is `"outright"` or `"calendar_spread"`; any other value is unknown.
- `side` is `1` for a buy parent order or `-1` for a sell parent order.
- `qty` is the positive total parent-order quantity.
- `decision_t`, `arrival_t`, `close_t` are the decision, venue-arrival and horizon times; valid causal order is `decision_t <= arrival_t <= close_t`.
- `decision_px`, `arrival_px`, `close_px` are integer ticks at those three times.
- `fills` is a list of `[t, px, qty]` executions: execution time, fill price in ticks, positive fill quantity. A fill time must lie in `[arrival_t, close_t]` inclusive.
- `phases` is a list of `[start_t, end_t, component]` classification intervals over the execution timeline. Intervals are half-open `[start_t, end_t)`: a fill at time `t` belongs to a phase when `start_t <= t < end_t`. `component` is `"impact"` or `"timing"`.

[EXCHANGE] ES contract economics as used by this task (CME ES specification recorded in BASELINE.md): one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. Convert a tick price difference to cents with the tick size for `leg`: outright 1250, calendar_spread 250. Report every money value in integer cents.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "arrival": int, "impact": int, "timing": int, "shortfall": int}`. For every early return all four numeric fields are 0.

1. If `side` is not `1` or `-1`, or `qty < 1`, or any fill `qty < 1`, or any of `decision_px`, `arrival_px`, `close_px` is `<= 0`, or any fill `px <= 0`, or any phase has `start_t >= end_t`, or any phase `component` is not `"impact"` or `"timing"`, return status `"invalid"`.
2. If `leg` is neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"`.
3. If `decision_t > arrival_t`, or `arrival_t > close_t`, or any fill `t < arrival_t`, or any fill `t > close_t`, return status `"causality"`.
4. If any two phase intervals overlap, meaning `start_a < end_b` and `start_b < end_a` for some distinct phases `a` and `b`, return status `"overlap"`. Touching endpoints (`end_a == start_b`) do not overlap.
5. If any fill time `t` is contained in no phase, return status `"unclassified"`.
6. If total filled quantity `F = sum(fill qty)` is greater than `qty`, return status `"overfill"`.
7. Otherwise return status `"ok"` with the attribution below.

[OWNER] For status `"ok"`, let `tick_cents` be 1250 for `outright` and 250 for `calendar_spread`, and let `s` be `side`. Every fill belongs to exactly one phase (the overlap check guarantees at most one; the unclassified check guarantees at least one). Compute in ticks:

- `arrival_ticks = qty * (arrival_px - decision_px)` over the full parent quantity from decision to venue arrival.
- `impact_ticks = sum over fills in an "impact" phase of qty * (px - arrival_px)`.
- `timing_ticks = sum over fills in a "timing" phase of qty * (px - arrival_px) + (qty - F) * (close_px - arrival_px)`. The second term is the opportunity cost of the unfilled quantity from arrival to the horizon, charged once to timing.
- `shortfall_ticks = sum over all fills of qty * (px - decision_px) + (qty - F) * (close_px - decision_px)`.

Then `arrival = s * tick_cents * arrival_ticks`, `impact = s * tick_cents * impact_ticks`, `timing = s * tick_cents * timing_ticks`, and `shortfall = s * tick_cents * shortfall_ticks`. By construction `arrival + impact + timing == shortfall` exactly in integer cents; any unfilled quantity is attributed to timing and never also to impact, and no fill is attributed twice. A zero fill list with no phases is valid when the other rules pass: `impact` is 0 and the full quantity appears in `timing` at `close_px` versus `arrival_px`.

[OWNER] `status` takes only `"invalid"`, `"unknown_leg"`, `"causality"`, `"overlap"`, `"unclassified"`, `"overfill"`, `"ok"`. Precedence among early returns is exactly the numbered order above.

## Provenance

[OWNER] No evidence-register Q-row exists for Q54: the register's assignment table (`EVIDENCE-REGISTER.md` section 2) has rows for Q01–Q20 only, and no row is invented for Q54; reuse and gap are stated inline here. E10 `rithmic-nt8-bridge` records bridge order-lifecycle, reconnect and reconciliation behaviour through 66 protocol vectors (`evidence/p1-rc2/vectors.json`); that lifecycle and reconciliation discipline is reused as behavioural reference, while its vendor wire semantics remain synthetic and outside the graded interface. E08 Bookmap MBO exporter evidence establishes that execution records carry aggressor and passive identities (73 % of TRADE records) and group execution_start/end, supporting per-fill attribution as a real reporting structure; no raw capture is graded. Fills-as-authoritative-reports and hard time order are `[OWNER]` contract rules of this synthetic task, not a capability established by E10. E03 `label_outcomes.py` models prices and costs in float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and has no integer-cent accounting or calendar-spread handling; it is not cited here for integer ticks/cents or tick sizes. Integer-cent arithmetic, the 5000-cent point value and the 1250/250 tick split are `[OWNER]`/`[EXCHANGE]` requirements; BASELINE.md supplies the [EXCHANGE] ES point and outright/calendar-spread tick economics.

[OWNER] Added here is the owner-defined three-component decomposition of implementation shortfall against a decision price, arrival price and horizon price: arrival charges the full quantity from decision to venue arrival, impact charges classified fills from arrival, and timing charges the remaining classified fills plus unfilled opportunity from arrival to close. Also added are the non-overlapping half-open phase classification, the precedence order for malformed, unknown-leg, causality, overlap, unclassification and overfill defects, and exact integer-cent sum identity. No existing engine implements this attribution and no commercial TCA output is reproduced.

## Boundaries

[OWNER] All packets, prices, fills, phases, times and quantities are synthetic. No real licensed market data, marker corpus, discovery or holdout records are used. This task controls no orders or capital.
[EXCHANGE] ES point value, outright minimum tick and calendar-spread minimum tick follow the CME ES contract specification recorded in BASELINE.md; no other exchange protocol or contract rule is asserted.
[VENDOR] No commercial TCA, Flow42 or TTW attribution behaviour is claimed, referenced for equivalence or asserted superior. The three-component decomposition and phase classification are owner definitions.
[EMPIRICAL] No measured execution shortfall distribution or observed TCA accuracy is supplied.
[HYPOTHESIS] That separating arrival, impact and timing costs improves execution decisions is unvalidated. The decomposition is an owner attribution contract on synthetic packets, not a market law.
