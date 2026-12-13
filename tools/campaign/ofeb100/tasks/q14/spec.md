# Q14 · When does the continuation thesis fail?

## Provenance

[OWNER] OFEB-100 t_bcbe03a6, packet q14-20261213T170059. The Q14 row of EVIDENCE-REGISTER.md (4271fe17) supplies the research premise. E02, evidence/flow_engine.py (de5b6008), _detect_breakouts, supplies the two-tick trigger, one-tick return checked first and 60-second acceptance. _combo_on_accept supplies the trend, participation and directional delta test. _combos_each_second A supplies the four-tick defense radius, two-tick rejection, opposing 20-contract delta and 60th percentile gate. We apply those ingredients to a synthetic continuation thesis. The ordered exhaustion → absorption → reload → flip requirement, one-shot breakout, data rules and decision precedence below are owner additions.

[VENDOR] E01, evidence/FLOW42-MATRIX.md (0cb202b0), VolDynamics and AbsorptionMap rows, is behavioral context only. Both have partial coverage. No vendor equivalence is assumed.

## Boundaries

[OWNER] This is a risk-critical decision audit. It grades no_entry_invalid_state, failsafe_on_stale_or_unknown and emergency_inhibition. The ledger is supplied through synthetic reports. No orders are sent. A single session uses relative nanoseconds and ticks from a fixed session origin. No raw feed, vendor wire mapping, detector reconstruction, session transition or trade correction is assumed.
[EXCHANGE] ES outright tick value is 1250 cents per contract per BASELINE.md and https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs .
[EMPIRICAL] No measured performance or marker data enters the task.
[HYPOTHESIS] Whether this sequence predicts a reversal remains open.

## Candidate contract

[OWNER] Return only one fenced ```python block defining assess(data). Use Python builtins only, no imports, I/O, environment access or subprocesses. Use integer arithmetic and return a fresh JSON-compatible dict on each independent call. Both calls on each input are scored. Budget 8192 tokens, grader timeout 300 seconds. All assertions must pass.

[OWNER] data has side (+1 long or -1 short), level (fixed thesis price), size (initial working entry contracts), decision_time_ns and events. All numbers are integers. Each event has kind, unique positive id (except identical replays), event_time_ns and recv_time_ns with event time <= receipt. Use only receipts <= decision_time_ns. Deduplicate by id, then process in (recv_time_ns,id) ascending order regardless of array order. The first copy wins. Time units are ns, prices integer ES outright ticks, quantities contracts, money cents. Inputs obey all stated preconditions.

[OWNER] Market events have kind "market" and fields seq (starting at 1), price, cue ("none", "exhaust", "absorb", "reload", "flip"), direction (-1,0,1), delta (signed 30-second contracts), pct (integer volume percentile 0..100), trend (0 or 1). Require consecutive seq and nondecreasing market event times in receipt order. On first violation freeze all market processing before that row for this call. Only a new complete replay can restore the chain. Market history remains evidence. The latest trusted market price marks the ledger even if stale. With no trusted market use zero unrealized P&L.

[OWNER] Start stage 0, invalid_id 0, no breakout. For each trusted market row compute x = side * (price - level), flow = side * delta. Until invalidation, update in this order.

1. Start the only breakout at the first x >= 2. On subsequent rows while pending, x <= -1 immediately invalidates ("failed", even at maturity). Otherwise at elapsed market event time >= 60000000000, resolve once. Accept if trend == 1, pct >= 70 and flow > 0 on that row, else invalidate ("weak"). Acceptance persists unless the chain invalidates. No clock-only transition.
2. Unless already invalid, attempt the chain even before breakout or after acceptance. A direction == side "exhaust" starts or restarts stage 1. From 1, "absorb" with direction == side (absorbed aggressor) and abs(x) <= 4 advances to 2. From 2, "reload" with direction == -side (defender) and abs(x) <= 4 advances to 3. From 3, "flip" with direction == -side, x <= -2, flow <= -20 and pct >= 60 advances to 4 and invalidates ("flip"). Ignore all other cues including direction 0. First invalidation freezes stage and records that row's id as invalid_id. Keep processing marks and controls.

[OWNER] Process these other kinds regardless of age, market gaps or invalidation. Initially connected, uninhibited, flat with size working and zero costs.

- "halt" latches inhibition. Only "release" clears it. "disconnect" sets state unknown until "sync", which certifies the complete fill history already received, restores connectivity and replaces working quantity with its working field.
- "cancel" requests cancellation without changing working. "ack" zeros working. "fill" has qty and price and consumes qty working even during cancellation or disconnection. Append qty entry units at price. "close" has qty and price and removes qty oldest open units FIFO. Reports are valid in receipt order and never overfill or reverse. Each fill or close costs 625 cents per unit once. No cost on sync.
- For each closed unit realized gross cents = side * (close price - entry price) * 1250. For each open unit use mark instead of close price for unrealized gross cents. Keep individual prices through fractional averages.

[OWNER] Return exactly these keys. stage and invalid_id as above, position (side times open count), working (unsigned), realized and unrealized (gross sums), costs (positive expense or zero), net (realized + unrealized - costs), and decision (first matching string below). All except decision are integers. The decision concerns permission to continue working the entry. It never changes the ledger.

1. "halt" if inhibited.
2. "unknown" if disconnected, a market sequence/time violation occurred or no trusted market exists.
3. "stale" if decision_time_ns minus latest market event_time_ns exceeds 5000000000.
4. The stored "failed", "weak" or "flip" if invalid.
5. "done" if working is zero.
6. "wait" if no accepted breakout or stage is nonzero.
7. "permit" otherwise.
