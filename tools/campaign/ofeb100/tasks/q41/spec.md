# Q41 · Hidden liquidity formation from replenishment asymmetry

## Provenance

[OWNER] No register row; reuse and gap stated inline. EVIDENCE-REGISTER.md has
rows only for Q01–Q20, so Q41 cites no Qnn register row and reuses E01, E02, E08 and E09.
E01 evidence/FLOW42-MATRIX.md line 20 records the local iceberg proxy.
E02 evidence/flow_engine.py lines 35 and 213–232 supply passive-ID accumulation,
peak display sampled at trades and both inclusive size gates. Reuse those ingredients
but recompute at decision time instead of latching the first crossing. E08 motivates
explicit handling of incomplete identity. Q41 adds capped restoration and a comparison
across sides with different executed volumes. The thresholds for comparison are
synthetic and fixed before fixture construction.

## Boundaries

- [VENDOR] E09 IcebergDetector and E01 serve as context only. No vendor output,
  duration rule, equivalence or superiority is scored.
- [EXCHANGE] No exchange wire layout, order priority or recovery rule is assumed.
- [EMPIRICAL] No measured performance claim. All inputs are synthetic. No E07 markers used.
- [HYPOTHESIS] Uneven restoration may reflect reserve liquidity. Independent visible
  orders can produce similar evidence. Reserve identity, size and predictive value
  remain unresolved.
- [OWNER] This is a market observation exercise without execution, risk or trading
  decisions. One fixed bid/ask pair per epoch. Absolute times avoid calendar and DST
  logic. RESET also models a session transition. The normalized observation includes
  modifications and cancellations in its net depth change. No raw book reconstruction
  or aggressor flag is required.

## Candidate contract

[OWNER] Implement a pure Python 3 function `assess(data)`. Return your entire answer
as one ```python fenced block ending with ```, containing the module and no prose.
Use only integer arithmetic, no I/O or external state. Standard library only.
Each input is called twice with fresh copies in one process. Both returns must match.

[OWNER] Input is a dict with integer `decision_time_ns` and list `events`. Each event
has integer `event_time_ns`, `recv_time_ns`, positive integer `seq` and string
`kind`. Times are absolute nanoseconds with event time at or before receipt.
Keep only receipts at or before decision time. Collapse identical sequence numbers
(retransmissions differ only in receipt time), then process in increasing sequence
order regardless of arrival or array order. Use only the suffix beginning at the
highest visible RESET, including it. Without a RESET, or if any sequence through
the highest visible sequence in this suffix is missing, abstain with GAP.
A RESET starts an empty epoch at any sequence. No trailing sequence is promised.

[OWNER] The only other kinds are TRADE and BUST. A BUST has integer `target` naming
an earlier TRADE sequence in this epoch. Remove that observation entirely after
checking continuity. A BUST whose `target` is not a surviving TRADE in this epoch
is ignored; repeated BUSTs of the same target have no further effect. Remaining
observations are self-contained. Each TRADE has
`side` (passive BID or ASK), `id` (positive integer passive ID or 0 for unknown),
and positive integers `before` (displayed lots of that order immediately before
execution), `qty` (lots executed, at most before), and nonnegative integer `after`
(display of that same order at the end of its nonoverlapping observation, zero if
gone). IDs are scoped by side and epoch. Quotes may change between observations.
Any surviving unknown ID gives abstention ID. Next, if either side has fewer than
30 executed lots in total, abstain with THIN, including for an empty epoch.

[OWNER] For each side sum all surviving qty as V and sum per-trade
`min(qty, max(0, after - (before - qty)))` as R. Include even small orders.
A side qualifies if at least one individual ID there executed at least 30 lots
AND at least four times its own maximum before across surviving trades.
Flag a side only if it qualifies and its R/V exceeds the other side's R/V by
at least 1/4 (inclusive, compare by exact cross multiplication). Both sides
may qualify. Never fall back to a weaker side. With adequate data and no flag
return NONE, including ties.

[OWNER] Return exactly a dict with keys `state`, `reason`, `bid`, `ask`.
Abstentions have state ABSTAIN, reason GAP, ID or THIN in that precedence,
and both lists empty. Otherwise state is BID or ASK with reason ASYMMETRY,
or NONE with reason NO_SIGNAL. Each lowercase side key then contains
[V, R, qualifying_ID_count] as a list of three integers. A flag reports
evidence consistent with formation only.
