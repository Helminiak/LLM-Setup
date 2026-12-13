# Q18 • What survives execution costs?

## Provenance

[OWNER] OFEB-100 t_f319caba, validation exercise, non-risk-critical. PROMPT.md and the Q18 register row govern this packet. The Q41–100 map has no Q18 row. Score one point for full agreement. Budget 8192 tokens, 300 s check timeout.

[EMPIRICAL] E08 via E01, evidence/FLOW42-MATRIX.md, final section, reports grouping by execution boundaries in a 5.9 h exporter sample. E02 evidence/flow_engine.py on_trade and _agg_complete illustrate grouping. Reuse one aggressor sweep with several prints as one event. These are behavioural references only.

[OWNER] E03 evidence/label_outcomes.py outcome and its header supply conservative stop precedence, eight-tick target, 8/12 stops and one tick round trip. This task adds passive queue depletion, receipt-time revisions, partial fills and explicit range ties. Passive fills replace E03's slipped entry. The fixture supplies the horizon.

## Boundaries

[EXCHANGE] ES outright tick value is 1250 cents per contract per BASELINE.md and [CME contract specifications](https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs).

[HYPOTHESIS] Actual latency, queue priority and counterfactual fills are unknown. [VENDOR] No vendor protocol, detector equivalence or true order type is asserted or scored.

[OWNER] Only synthetic separate trials are used. No markers, calendar inference, live controls or cross-session state. Expectancy here is descriptive accounting. Uncertainty is unestimated even for profitable samples. No inference or selection is licensed. E04 evidence/aggregate.py would require frozen definitions before validation, session controls, LOSO at every stop, session-block bootstrap and BH for research evaluation.

## Candidate contract

[OWNER] Implement simulate(batch) in Python 3. Return only one fenced ```python block closed with ``` on its own line, no prose. Use integer arithmetic exclusively. Optional imports are collections, itertools, math, typing. No I/O, environment access, processes or network. Both calls on fresh copies in the same process must return identical correct native JSON objects. No extra keys.

[OWNER] batch has only trials, a list of independent single-session replays. Each trial has integer fields side (+1 long or -1 short), limit (ticks relative to 5000 ES points), size (positive contracts), ahead (nonnegative contracts), live_ns, cancel_ns, end_ns (strictly increasing), stop (8 or 12), decision_time_ns, last_seq (nonnegative expected sequence count at decision) and a list events. Times are integer UTC nanoseconds. Inputs satisfy this schema.

[OWNER] Each event has seq (positive), rev (nonnegative), event_time_ns, recv_time_ns (at least event time) and kind. Use only seq 1 through last_seq received by decision_time_ns inclusive. Keep highest visible rev per seq, identical duplicates count once. A revision replaces an entire record. Replay in seq order (nondecreasing event time, even on shuffled delivery). Any missing sequence invalidates the entire trial, even after an apparent exit. A late replay can restore it at a later decision.

[OWNER] During [live_ns,cancel_ns) by event time only "sweep" events matter. Each has aggressor (+1 buy, -1 sell, 0 unknown) and prints, a list of [tick price,positive contracts] pairs, possibly empty after a bust. Only opposite aggression at exactly limit consumes ahead first then fills up to size at limit. Ignore unknown aggression, other levels and mere touches. Accumulate across sweeps. Cancel remaining entry at cancel_ns.

[OWNER] From cancel_ns inclusive through end_ns inclusive use only "range" events with low, high, close ticks (low <= close <= high). No exits before cancel. For filled quantity exit all at first range touching or crossing limit - side*stop ("stop") or limit + side*8 ("target"), exactly at that barrier. Stop wins simultaneous hits. Otherwise close at the end_ns range close ("time") or mark at the latest visible range close ("open", use limit if none). At or after end_ns the end range is guaranteed on complete inputs. Nothing after exit affects P&L.

[OWNER] Return rows in trial order and the following batch totals. Each row has exactly status, filled, realized, unrealized, gross, costs, net, risk. Missing data takes precedence ("unknown", all numbers zero), then zero fill ("unfilled", all numbers zero), then the four filled statuses above. All amounts are cents. Gross = side*(exit or mark price minus limit)*filled*1250, allocated entirely to realized on exit or unrealized while open, other field zero. Each executed side costs 400 commission plus 225 fees per contract. No extra slippage. Net = gross minus costs. Risk is additional loss from mark to modeled stop including remaining exit fees for open contracts, gross + filled*(stop*1250+625), otherwise zero. It is no gap guarantee.

[OWNER] Top-level keys are rows, closed, net_closed, expectancy, uncertainty. Count only stop, target and time trials in closed. Sum their net in net_closed. Expectancy per closed trial is the unreduced pair [net_closed,closed], or [] if none (both totals zero). uncertainty is always "unestimated".
