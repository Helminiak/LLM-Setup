# Q48 — Is a widened spread a signal or a cost?

[HYPOTHESIS] Widening beyond the normal spread may be informed flow that predicts a continuing move, or mere liquidity withdrawal whose crossing cost is not recovered. Given one ES quote snapshot that is causal at the decision time and a realised forward move, classify the widening and price the trade in integer cents.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining assess(packet). Use integer arithmetic only, no floating point, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader compares two fresh calls on each input in one process.

[OWNER] Input is a dict with the following keys. All numbers are integers and all prices are integer ticks of the instrument.

- instrument is "outright" or "calendar_spread".
- decision_ts is the decision time on the quote clock; max_age is the largest admissible age in seconds at that decision.
- qty is a positive integer number of contracts; side is "buy" or "sell".
- baseline_spread_ticks is the positive integer normal spread in ticks.
- forward_move_points is the signed realised index move in whole points over the horizon, positive when the index rose. It prices the gross for instrument "outright" only.
- forward_spread_ticks is the signed realised change in the calendar-spread price in calendar-spread ticks (0.05 points each) over the horizon, positive when the spread price rose. It prices the gross for instrument "calendar_spread" only.
- quotes is a list of [ts, bid, ask] snapshots. Times are unique, bids are strictly below asks, and the list may be unordered. Later snapshots may exist and must be ignored.

[OWNER] ES contract economics are [EXCHANGE]: one index point is 5000 cents per contract; an outright tick is 0.25 points = 1250 cents; a calendar-spread tick is 0.05 points = 250 cents. The instrument selects the tick value: outright uses 1250, calendar_spread uses 250.

[OWNER] Cost and reference convention: the forward move is measured from the causal quote's mid-price, and cost_cents charges the full quoted bid-ask spread once per contract as a round trip (half the quoted spread on entry and half on exit) against that same mid-price reference. gross_cents therefore contains no spread crossing and net_cents = gross_cents - cost_cents is the round-trip result. This is a stated accounting convention for this synthetic exercise, not a claim about queue position, latency or realised fills.

[OWNER] Apply these rules in order and return exactly {"status": string, "spread_ticks": int, "excess_ticks": int, "cost_cents": int, "gross_cents": int, "net_cents": int}.

1. If instrument is not "outright" or "calendar_spread", or side is not "buy" or "sell", or qty is not an integer or qty <= 0, or max_age < 0, or baseline_spread_ticks <= 0, return status "invalid" with all five numeric fields 0. This check precedes all quote handling.
2. Keep only quotes with ts <= decision_ts. If none remain, return status "unknown" with all numeric fields 0.
3. Take the kept quote with the largest ts (the causal quote). If decision_ts minus its ts is strictly greater than max_age, return status "stale" with all numeric fields 0. Equality with max_age is admissible. Future quotes never rescue a stale causal quote.
4. Let spread_ticks = ask - bid and excess_ticks = max(0, spread_ticks - baseline_spread_ticks). Let tick_cents be selected by instrument as above. Let cost_cents = qty * spread_ticks * tick_cents. For "outright", let the move be forward_move_points in whole points worth 5000 cents per contract per point; for "calendar_spread", let the move be forward_spread_ticks in calendar-spread ticks worth 250 cents per contract per tick. Let the favourable move be that move for a buy and its negation for a sell. Let gross_cents = qty * favourable_move * move_cents (where move_cents is 5000 for outright points and 250 for calendar-spread ticks) and net_cents = gross_cents - cost_cents.
5. Status is "normal" when excess_ticks == 0. Otherwise, when net_cents is strictly positive, status is "signal"; when net_cents <= 0, status is "cost". Exact integer signs decide; there is no rounding.

[OWNER] Precedence of statuses is invalid, then unknown, then stale, then normal, signal, cost. Rule 4 runs only after rules 1 to 3 pass. Both the classification and every integer field are graded.

## Provenance

[OWNER] Q48 register entry is established by this assignment under EVIDENCE-REGISTER.md and the assignment map domain "spread and queue economics". E01 FLOW42-MATRIX.md and E05 THEORY_OF_OPERATION.md provide commercial context only and are not used as an oracle. E02 flow_engine.py supplies the causal quote and point-in-time state discipline reused here. E03 label_outcomes.py supplies the cost-accounting stance that a signal edge must be compared against the stated cost model in the same units. E08 Bookmap exporter evidence supplies the order-book context but no queue position or latency is claimed. The ES tick table is taken directly from the verified exchange baseline (CME Group ES contract specification, recorded in BASELINE.md). BASELINE.md is the source of the 5000 / 1250 / 250 cent constants.

[OWNER] Added here are the single causal snapshot selection with an explicit stale abstention, the distinction between an outright tick and a calendar-spread tick in the cost, the widening threshold against a stated baseline, and the strict inequality separating a signal from a cost. This assignment does not model queue position, latency, partial fills, or any commercial detector's behaviour.

## Boundaries

[OWNER] The packet format, thresholds max_age and baseline_spread_ticks, side, quantity and forward_move_points are a synthetic contract defined for this assignment. No real order book, holdout marker, or live account data is used; this is a calculation exercise and controls no orders or capital.
[EXCHANGE] ES point, outright tick and calendar-spread tick values are the verified CME contract values recorded in BASELINE.md. No other exchange rule is asserted.
[VENDOR] No commercial detector, Rithmic, NinjaTrader or Flow42 behaviour is claimed, matched or ranked.
[EMPIRICAL] No measured market distribution is supplied; no statistical estimate is graded.
[HYPOTHESIS] Whether widening predicts continuation is not graded. Grading uses the supplied forward_move_points only to classify a single synthetic event under the stated cost rule; "signal" does not assert a general predictive edge.
