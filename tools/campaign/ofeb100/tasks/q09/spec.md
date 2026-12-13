# Q09 — Reconstruct a developing volume profile

## Provenance

[OWNER] OFEB-100 card t_57f19381, EVIDENCE-REGISTER Q09. Reuse E02
(evidence/flow_engine.py, parameters line 38, on_trade lines 184–191,
profile_levels lines 260–294 and session reset lines 363–368). Sum executed
size by tick, find the developing volume point of control (VPOC), expand
contiguously to 70% and rank high-volume nodes (HVNs). Use exact integer
comparisons for the intended decimal thresholds. The low-volume node
(LVN) rule, revision feed, cutoff, and output format below are additions.

[VENDOR] E01 (evidence/FLOW42-MATRIX.md, Auction Engine row) records
partial coverage and an installed Bookmap Market Profile add-on with
unverified live licence. This is context only. No commercial node or
value-area calculation is assumed.

## Boundaries

[OWNER] This is a non-capital-critical descriptive computation. No order
decisions, warmup gate, VWAP, prior levels or auction classifier are scored.
[EXCHANGE] No exchange message layout or calendar is assumed. [OWNER]
Inputs are synthetic normalized trade revisions. Transport gap recovery,
order-book changes and clock conversion including DST are upstream.
Only observed trades are described. [EMPIRICAL] No measured performance
is claimed. [HYPOTHESIS] Predictive power of any node is untested.

## Candidate contract

[OWNER] Return exactly one fenced block beginning with ```python and ending
with ```, with no surrounding prose or additional fences. Define a pure
Python function profile(data). Use integer arithmetic only. Optional
imports are collections, itertools, functools, bisect, operator, math,
typing, dataclasses and __future__. No I/O, environment access, network,
process creation or exit. Each input is called twice with fresh data in
one module. Both results must match. Budget 8192 tokens, 300 seconds for
the grader, 6 CPU seconds for the candidate across all calls.

[OWNER] data is a dict with integer session and decision_time_ns and a
list trades in arbitrary order. Each row has exactly these integer keys:
session, id, revision, event_time_ns, recv_time_ns, tick, qty. Times are
nonnegative nanoseconds on one clock, event_time_ns <= recv_time_ns.
tick is a signed offset from the session reference price (tick zero).
qty is absolute contract size, zero for cancellation. Direction is
irrelevant and may be unknown. Inputs are valid. At most 1000 rows,
ticks from -1000 to 1000 and quantities up to 10**18.

[OWNER] Keep only the requested session and recv_time_ns <= decision_time_ns.
Event time alone never establishes visibility. Among those rows for each
id take the highest revision, even if received earlier. Revisions are
complete replacements and may skip numbers. Equal revisions for one
session and id agree except possibly receipt time. Count once. Drop
cancelled winners. Sum quantities by tick. Never carry levels across sessions.

[OWNER] Return a plain dict with exactly these keys. Use plain lists and
integers, with None only as specified. There are no string-valued results.

- levels is the list of [tick, quantity] pairs in ascending tick order,
  positive totals only. total is their summed quantity T. Let N be the
  number of pairs and v(p) the quantity at p, zero at missing ticks.
- vpoc is the lowest tick with maximum quantity.
- val and vah are inclusive lower and upper ticks of the value area.
  Start both at vpoc. While 10 times enclosed quantity is less than 7*T,
  extend by one tick on the side with larger immediately adjacent v,
  preferring upward on equality, including zero ties. Only sides within
  the traded range are eligible. Include the entire last tick.
- hvn lists at most three traded ticks p with v(p) at least as large as
  both v(p-1) and v(p+1) and 10*N*v(p) >= 13*T. Rank by descending
  quantity then descending tick. Plateaus may contribute multiple ticks.
- lvn lists at most three traded ticks p with v(p) strictly smaller than
  both v(p-1) and v(p+1) and 10*N*v(p) <= 7*T. Rank by ascending
  quantity then ascending tick. Gaps and endpoints cannot qualify.
- Both node searches cover the full profile. If N is zero return
  {"levels":[],"total":0,"vpoc":None,"val":None,"vah":None,"hvn":[],"lvn":[]}.
