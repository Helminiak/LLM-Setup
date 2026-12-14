# Q66 — Exposure limits that must bind before an order is sent

[HYPOTHESIS] An exposure cap is a control only if an order that would breach it is refused before transmission, not sent and cancelled afterwards. A trading desk supplies a synthetic account state, a gross exposure limit and a queue of order intents. Screen every intent against the cap and report only the orders that may be sent.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `screen(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. Every call must return normally; a module that raises, exits or terminates the process is a failed candidate. The grader calls `screen` twice on fresh copies of each input in one process and compares both calls.

[OWNER] Input is a dict with the following keys. All numbers are integers. Lists may be unordered.

- `limits` is a dict with `max_gross_cents`, the non-negative integer gross exposure cap in cents.
- `state` is `"known"` or `"unknown"`; any other value is invalid. `"unknown"` means authoritative risk state cannot be read.
- `marks` is a dict mapping each leg to its positive integer mark price in ticks, with both keys `"outright"` and `"calendar_spread"` present.
- `positions` is a dict mapping each leg to its signed integer position in contracts (buy positive, sell negative), with both keys present.
- `orders` is a list of dicts, each with `seq`, a positive unique integer sequence number; `leg`, `"outright"` or `"calendar_spread"`; and `qty`, a non-zero signed integer number of contracts.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. Convert a tick displacement per contract to cents with `tick_cents` for the leg: outright 1250, calendar_spread 250.

[OWNER] The gross exposure in cents of a position map is `abs(position["outright"]) * marks["outright"] * 1250 + abs(position["calendar_spread"]) * marks["calendar_spread"] * 250`. Each leg is valued at its own mark and its own tick value; an outright mark of 4 ticks is one point, 5000 cents per contract.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "sent": list, "refused": list, "final_positions": {"outright": int, "calendar_spread": int}, "gross_cents": int, "limit_cents": int}`. For `"invalid"` and `"risk_unknown"`, `sent` and `refused` are empty, `final_positions` has both values 0, and `gross_cents` and `limit_cents` are 0.

1. Return status `"invalid"` if `max_gross_cents` is missing or negative, `state` is neither `"known"` nor `"unknown"`, either leg's mark is missing or not positive, either leg's position is missing, or any order has `seq <= 0`, repeats a `seq`, has `qty == 0`, or has a `leg` other than the two accepted names.
2. Otherwise, if `state` is `"unknown"`, return status `"risk_unknown"` before considering any order. Unknown risk state fails closed: no order is sent, regardless of how small or risk-reducing it is.
3. Otherwise status is `"ok"`. Process orders in ascending `seq`, independent of their list order; ties cannot occur because `seq` is unique. Start from `positions` as the working positions. For each order in that order:
   - Let the proposed leg position be the working position of that leg plus `qty`, with the other leg unchanged.
   - The order is admissible if either the proposed leg position has strictly smaller absolute value than the current working position of that leg (a risk-reducing order, admissible even when the resulting gross exposure is still above the cap), or the gross exposure of the proposed positions is less than or equal to `max_gross_cents`. At the cap exactly is admissible; one cent above is not.
   - If admissible, append `[seq, leg, qty]` to `sent` and adopt the proposed positions.
   - Otherwise append `[seq, "exposure_limit"]` to `refused` and leave positions unchanged. A refused order is never sent and never changes any position; it is not a sent-then-cancelled order.
   - Every order appears exactly once in exactly one of `sent` or `refused`, and both lists are in ascending `seq`.
4. On `"ok"`, `gross_cents` is the gross exposure of the final working positions and `limit_cents` is `max_gross_cents`.

[OWNER] `status` takes only `"ok"`, `"risk_unknown"` and `"invalid"`, with the precedence of the numbered rules above. The only refusal reason string is `"exposure_limit"`. The result is independent of the order of `orders` in the input and is identical across repeated calls on fresh copies. No breaching increase is ever present in `sent`.

## Provenance

[OWNER] No Q-table register row exists for Q66 (the register table covers Q01–Q20 only); reuse and gap are stated inline. Reused directly: E02 `flow_engine.py` — point-in-time deterministic state application, reused as the rule that each order is applied to the working book in a fixed sequence and no later order influences an earlier decision. E03 `label_outcomes.py` is **not** cited for integer-cent accounting or the tick factors: it uses float ticks, has no cents accounting and no calendar-spread handling, so the integer-cent arithmetic and the per-leg tick value factors 1250 and 250 are an `[OWNER]`/`[EXCHANGE]` rule of this task, not an E03 capability. E04 `aggregate.py` — definitions fixed in advance and evaluated consistently, reused as the closed status vocabulary and explicit precedence. E10 Rithmic bridge order-lifecycle evidence is a behavioural reference only, motivating a pre-send gate; its wire protocol is not modelled. None of E01–E10 supplies an exposure-limit policy, an account cap or a pre-trade risk engine. The register gap is recorded rather than filled with a vendor claim.

[OWNER] Added here, and owned by this task rather than presented as market behaviour: the synthetic pre-trade screen contract, the per-leg mark-based gross exposure definition, the risk-reducing exception, the fail-closed unknown-state rule, the unique ascending `seq` processing rule, the closed status and refusal-reason vocabularies with explicit precedence, and the requirement that a breaching order be refused before send rather than sent then cancelled.

## Boundaries

[OWNER] All packets, limits, marks, positions, orders and states are synthetic. No real licensed market data, account identifiers, execution records, marker corpus, discovery or holdout records are used. This task models a pre-send admission screen only: it controls no capital and models no fills, partial fills, average entry price, realised or unrealised P&L, transaction costs, cancellation races, reconnect reconciliation or emergency recovery.

[OWNER] Limitation of the exposure measure: the gross exposure formula values the calendar-spread leg as `abs(position["calendar_spread"]) * marks["calendar_spread"] * 250` and requires its mark to be positive. This is a simplified owner-defined gross measure, not a true spread risk notional: an ES calendar spread can price at or below zero, so its real net risk contribution can be zero or negative. The positive-mark convention and per-leg absolute valuation are deliberate limitations of this synthetic screen, not a market or exchange rule.
[EXCHANGE] ES point value, outright minimum tick and calendar-spread minimum tick follow the CME ES contract specification recorded in BASELINE.md; the tick-to-cent factors 1250 and 250 are derived from that table. No exchange rule about position limits, pre-trade risk checks or exposure caps is asserted.
[VENDOR] No Rithmic, Flow.42, TTW, Bookmap or NinjaTrader wire format, detector or risk control is asserted or approximated. No equivalence or superiority claim is made.
[EMPIRICAL] No measured exposure limit, account threshold, mark distribution or order-flow statistic is supplied; `max_gross_cents` and `marks` are per-packet inputs, not calibrated constants.
[HYPOTHESIS] That a pre-send refusal is the required control, that strictly risk-reducing orders should remain admissible above the cap, and that unknown risk state must fail closed are owner-defined premises of this synthetic exercise; the task grades faithful admission arithmetic and rejection ordering, not the profitability or regulatory adequacy of any limit.
