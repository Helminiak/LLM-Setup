# Q59 — Can the decision log substantiate the reported VPOC?

## Provenance

[OWNER] Q59 register entry (audit and reporting, t_760f9bfb). E02
`evidence/flow_engine.py` lines 184–192 and 260–265 establish the DR100
developing profile requirement. Reuse accumulation of contract volume by
price and the first maximum in ascending price order. E01
`evidence/FLOW42-MATRIX.md` line 7 places that profile in the Auction Engine
comparison. The added audit reconstructs which trade versions entered each
snapshot and distinguishes contradictory claims from incomplete evidence.
The source does not establish the journal format or decision cursor below.

## Boundaries

- [OWNER] All instructions below define a synthetic, read-only audit. It
  neither controls capital nor evaluates fills, performance or risk. Knowledge
  here means inputs in the strategy's recorded consumed prefix. Actual internal
  reasoning or use of those inputs cannot be inferred.
- [VENDOR] E01 is context only. No commercial classifier, callback timing or wire behaviour is scored.
- [EXCHANGE] No exchange sequence, recovery, clock or session rules are assumed.
- [EMPIRICAL] No captured trades, markers, holdout observations or fitted thresholds are used.
- [HYPOTHESIS] No prediction or trading edge is asserted or graded.

## Candidate contract [OWNER]

Submit only one fenced ```python block defining reconstruct(record) in Python 3.
Use integer arithmetic only, no imports, I/O or retained state. Each call is
independent, including two calls with fresh copies of each input in one process.
Return plain JSON-compatible dicts and lists with exact fields and order of
list elements as specified. Both calls are checked.

The input dict has two lists, events and decisions, each possibly empty and
in arbitrary order. All fields are integers. Times are nonnegative nanoseconds
from one common origin. Session IDs are explicit, independent of civil time.
Prices are signed ticks relative to the session opening reference (zero).
Each event dict contains exactly these fields:

- session, seq, trade are positive IDs. seq is a session-local strategy journal
  slot starting at 1. trade identifies a trade within that session.
- event_time_ns is source time, possibly skewed. recv_time_ns is when this
  copy became available to the strategy.
- ticks and qty give the full replacement price and quantity in contracts.
  Positive qty inserts or replaces trade. Zero qty removes it if present
  (ticks ignored for removal). Reinstatement is allowed.

Each decision dict has session, decision_time_ns, through and claim. through
is the inclusive consumed sequence cursor (0 to 10000). claim is the
reported signed volume point of control (VPOC) tick, never evidence for
filling gaps. Return {"audits": [...]} with one dict per decision in input order.

1. **visible_prefix**. Consider only this session's slots 1 through through
   inclusive with recv_time_ns <= decision_time_ns. Neither source time nor
   file order establishes availability or replay order. A later copy may
   recover a gap for a later decision only.
2. **record_integrity**. Inspect every required slot in ascending order.
   Copies with identical (event_time_ns, trade, ticks, qty) count once even
   if receive times differ. At the first defective slot stop and return for
   this decision {"status":"missing","slot":s,"active":[],"profile":[],"vpoc":[]}
   where s is the absent slot. Use "conflict" instead of "missing" for
   multiple distinct versions at that slot. This takes precedence over any
   claim comparison, even if a later slot overwrites the disputed trade.
3. **version_lineage**. For a complete prefix apply each slot once in seq
   order. active lists [trade, last_update_seq] for every surviving trade
   sorted by trade ID, including trades away from the VPOC.
4. **profile_verdict**. Sum surviving quantities by tick across trades.
   profile lists [ticks, total_qty] in ascending tick order. vpoc is [tick]
   for the greatest total, choosing the lower tick on ties. status is
   "supported" if that tick equals claim and "contradicted" otherwise.
   With no surviving trades status is "empty" and all three lists are [].
   Complete results always have the same five keys status, slot, active,
   profile, vpoc with slot 0. No other statuses are valid.
