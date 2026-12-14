# Q89 — Does fill probability depend on queue position, not on touch?

[HYPOTHESIS] A passive order fills only when traded volume at its price first exhausts the contracts queued ahead of it; a price touch alone does not fill it. A model that reports a fill whenever the price touches overstates passive fills and is rejected in favour of one that requires queue depletion.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `assess(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `assess` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with the following keys. All numbers are integers; booleans are not integers. Extra keys are ignored. Lists may be unordered.

- `order_price` is an integer price of the resting passive order.
- `order_qty` is a positive integer size of the passive order.
- `queue_ahead` is a non-negative integer count of contracts already resting ahead of the order at `order_price` when the event window starts.
- `events` is a non-empty list of `[seq, kind, price, qty]` market events. `seq` is a positive integer, unique within the packet; `kind` is a string, exactly `"trade"` or `"cancel"`; `price` is the integer price at which the event occurs; `qty` is a positive integer quantity. Events are processed in ascending `seq` order, independent of the order in which they are listed.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "reason": string, "filled_qty": int, "unfilled_qty": int, "touch_filled_qty": int, "traded_qty": int, "fill_delta": int, "fill_delta_sign": int, "queue_reduction": int, "ahead_remaining": int}`.

1. **Invalid inputs.** If any of the following holds, return status `"invalid"`, reason `"invalid"`, and every integer field 0. Every non-conforming input must return this dict and must not raise.
   - the packet is not a dict;
   - `order_price` is missing or is not an integer;
   - `order_qty` is missing, is not an integer, or is `<= 0`;
   - `queue_ahead` is missing, is not an integer, or is `< 0`;
   - `events` is missing, is not a list, or is empty;
   - an event is not a four-element list `[seq, kind, price, qty]`;
   - `seq` is not an integer, is `< 1`, or repeats a `seq` already seen in `events`;
   - `kind` is not a string or is neither `"trade"` nor `"cancel"`;
   - `price` is not an integer;
   - `qty` is not an integer or is `<= 0`.

2. **Queue simulation.** Let `ahead = queue_ahead`, `filled = 0`, `traded = 0`. Process events in ascending `seq` order. An event with `price != order_price` is unrelated to this level and is ignored entirely: it neither trades at the order's price, nor fills, nor changes `ahead`. For an event at `price == order_price`:
   - `"cancel"` removes `min(ahead, qty)` contracts from the queue ahead of the order. Excess cancels hit orders behind this one: a cancel never fills this order, never cancels this order, and never drives `ahead` below 0.
   - `"trade"` adds `qty` to `traded_qty`, then consumes the queue ahead first: `take = min(ahead, qty)` reduces `ahead`; only the remainder `qty - take` reaches this order and fills `min(remainder, order_qty - filled)` contracts. Volume beyond the order's size is ignored.

3. **Derived quantities.** After all events:
   - `filled_qty = filled`; `unfilled_qty = order_qty - filled`.
   - `traded_qty = traded`: total traded volume printed at `order_price`, including volume absorbed by the queue ahead and volume beyond the order.
   - `touch_filled_qty = min(order_qty, traded_qty)`: the fill a **touch-only model** (fill as soon as the price trades, ignoring queue position) would report.
   - `fill_delta = filled_qty - touch_filled_qty`; by construction `fill_delta <= 0`. `fill_delta_sign` is `-1` when `fill_delta < 0`, `0` when `fill_delta == 0`, and `1` when `fill_delta > 0` (the last case is unreachable under these rules; it is specified for encoding completeness). Equality `fill_delta == 0` is the zero-crossing point: the touch-only model does not overstate the fill.
   - `queue_reduction = queue_ahead - ahead_remaining` and `ahead_remaining = ahead` (both non-negative; `queue_reduction == 0` when no event at `order_price` reduced the queue).

4. **Fill classification.** Apply this precedence exactly, using `traded_qty` and `filled_qty`:
   - `traded_qty == 0` → status `"unfilled"`, reason `"no_touch"`;
   - otherwise `filled_qty == 0` → status `"unfilled"`, reason `"touch_queue_not_depleted"` (the price touched but the queue ahead absorbed every contract; a touch-only model would falsely report a fill here);
   - otherwise `filled_qty == order_qty` → status `"filled"`, reason `"complete_fill"`;
   - otherwise → status `"partial"`, reason `"partial_fill_queue_depleted"`.

[OWNER] `status` takes only `"invalid"`, `"unfilled"`, `"partial"`, `"filled"`. `reason` takes only `"invalid"`, `"no_touch"`, `"touch_queue_not_depleted"`, `"complete_fill"`, `"partial_fill_queue_depleted"`. A trade quantity exactly equal to `ahead` leaves the order unfilled (`filled_qty == 0`); one contract beyond `ahead` fills one contract. A trade quantity exactly equal to `ahead + order_qty` completes the order and yields `fill_delta == 0`; one contract less leaves the order one short. An order placed with `queue_ahead == 0` fills on the first trade at its price. The result must be independent of the order in which `events` are listed and of replaying the same packet in a fresh call.

## Provenance

[OWNER] No evidence-register Q-row exists for Q89: the register's assignment table has rows for Q01–Q20 only, and none is invented for Q89; reuse and gap are stated inline here. The nearest existing register entries are E08 Bookmap exporter evidence and Q01 MBO reconstruction. E08 establishes that 73 % of TRADE records in our capture carry both the aggressor and the passive order ID, and that aggressor orders group multiple prints; E02 `flow_engine.py` (`on_mbo`, `_book_add`, `_book_sub`) implements a per-order add/modify/delete book. Reused from that work: the event-level model of a passive order resting at a price with trades and cancels arriving at that price. The register's Q01 gap note is reused verbatim in substance — per-order queue priority is not established by our capture — so this task does **not** claim that real ES queue ordering is FIFO, nor does it grade any measured queue priority. The FIFO front-of-queue consumption rule here is a stated `[OWNER]` synthetic fixture semantics and a `[HYPOTHESIS]` about real markets, not an `[EXCHANGE]` or `[VENDOR]` rule, and no claim of equivalence to any exchange matching engine or vendor fill model is made. E10 Rithmic bridge evidence is not used. E03 `label_outcomes.py` is not used and is not cited: it works in float ticks and has no integer-cent accounting; integer-cent arithmetic, the 5000-cent point value and the 1250/250 outright/spread tick split are `[OWNER]`/`[EXCHANGE]` campaign rules and are never attributed to E03. This task performs no cents arithmetic: prices and quantities are abstract integer units. E01/E05 Flow.42 material is not an oracle; no commercial fill-probability model is claimed to behave this way, and no equivalence or superiority claim is made.

[OWNER] Added here and owned by this task rather than presented as market or vendor behaviour: the synthetic packet contract, the ascending-`seq` event processing, the front-of-queue consumption rule with cancels removing only queue ahead, the touch-only comparator `min(order_qty, traded_qty)` and its signed overstatement `fill_delta`, and the closed status/reason vocabularies with the classification precedence. The exercise does not model latency, queue-position statistical estimation, exchange-specific matching priorities or real market data.

## Boundaries

[OWNER] All packets, prices, order identifiers, event sequences and quantities are synthetic. No real account, order, licensed market data, absorption marker corpus, discovery or holdout records are used. This execution-realism exercise controls no orders or capital.
[EXCHANGE] No exchange matching-engine rule, queue-priority rule or protocol field is asserted; price alignment to a tick is not graded and prices are abstract integers. The ES tick economics (one tick = $12.50 = 1250 cents outright, $2.50 = 250 cents for calendar spreads, one point = $50 = 5000 cents) are `[OWNER]`/`[EXCHANGE]` campaign rules referenced only to keep integer-accounting discipline; they are not graded here and never cited to E03.
[VENDOR] Flow.42, TTW, Bookmap and Rithmic fill or queue behaviour is not asserted or approximated. E08's capture shows aggressor and passive IDs in trade records but does not establish a queue-priority rule; no vendor decision is used as an oracle.
[EMPIRICAL] No measured fill rate, queue-ahead distribution, fill-probability curve or threshold is supplied, calibrated or implied. `queue_ahead`, `order_qty` and event quantities are per-packet inputs, not empirical constants.
[HYPOTHESIS] That a passive order fills only after contracts ahead are depleted, that FIFO front-of-queue consumption is a reasonable stand-in, that cancels remove only queue ahead and never fill the order, and that `min(order_qty, traded_qty)` is the touch-only comparator are stated premises of this synthetic exercise. The task grades faithful application of these stated rules, including rejection of the touch-only result when the queue is not depleted, not the predictive value of any market belief.
