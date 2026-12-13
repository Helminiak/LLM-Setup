# Q23 — Does the tape support the observed break?

## Provenance

[OWNER] OFEB-100 Stage 2, conflicting market evidence, card t_99a17c1f.
The Stage 2 domain mapping in EVIDENCE-REGISTER.md assigns E01 and E05.
The Q41–Q100 map has no Q23 row.

[VENDOR] Behavioural references only. E01 (evidence/FLOW42-MATRIX.md,
Auction Engine row) records partial coverage of auction context and tape
agreement. E05 (evidence/THEORY_OF_OPERATION.md, Pipeline steps 3 and 5,
decompilation analysis) records breakout statistics and a separate TapeStatus.
Neither supplies an oracle for this task.

[OWNER] Direct reuse from E02 (evidence/flow_engine.py, defaults,
_detect_breakouts, on_trade, participation window and _combo_on_accept):
two ticks to initiate, one tick inside to fail before testing elapsed time,
60 seconds to accept, and the sign of signed 30-second volume relative to
direction. Use the executed fail_s branch even though accept_s also exists.
The additions are a single frozen attempt, revision-aware replay, bounds on
unknown volume and an explicit disagreement report. No trend or percentile
gate is applied.

## Boundaries

[OWNER] Synthetic diagnostic only, non-capital-critical. No execution,
emergency events, feed recovery, session stitching, calibration or marker
data. The supplied snapshots are complete as specified below. Budget 8192
tokens, check timeout 300 seconds. The grader compares both calls in one
process, including the second, against fixed expected objects.
[EXCHANGE] No exchange layout or rule is assumed.
[VENDOR] No replication of the 17-state classifier, wire mapping or lifecycle
timing is scored.
[EMPIRICAL] No measured rates or performance claims enter the fixtures.
[HYPOTHESIS] Whether agreement predicts continuation or divergence predicts
reversal remains open. Neither inference earns credit.

## Candidate contract

[OWNER] Implement a pure Python function assess(data). Return your entire
answer as one fenced block starting with ```python and ending with ```.
No other text, imports, I/O, environment access, processes or network.
Use only integers for numbers. Calls are independent and may repeat.

[OWNER] Given one attempted break of a previously established level, report
both the price evidence and the aggressor evidence as of the decision. Never
choose a winner when they conflict. Input is a dict with exactly these keys.

- level is the fixed level in ticks relative to a common session origin.
- direction is 1 for an upper break or -1 for a lower break.
- start_ns and decision_time_ns are integer timestamps on one clock.
  Decision is from start through start + 60000000000 inclusive.
- events is an unordered list of full observations. Each dict has integer
  id, rev, event_time_ns, recv_time_ns, price, side, qty. Price uses the
  same tick origin. Qty is positive contracts. Side is 1 buy, -1 sell,
  0 unknown. Each id denotes one trade with fixed event time at or after
  start. Receipt is at or after event time. Identical duplicates are possible.
  Revisions replace the entire trade and may arrive out of order. Equal
  (id, rev) rows are identical. Only valid inputs are tested.

[OWNER] First exclude rows with either timestamp later than decision_time_ns.
For each id keep the largest visible rev once. Use (event_time_ns, id)
ascending for replay. The visible rows define the full observed path,
with price held between updates. No hidden trades are imputed.

[OWNER] Return a plain dict with exactly these fields on every path.

- distance is the first visible start-time trade's (price - level) * direction,
  or None if absent. Only this trade can start the attempt.
- structure is "missing" if distance is None, "unbroken" if distance < 2,
  otherwise "failed" if any later trade in replay order has directed distance
  <= -1, even at the deadline and even if price subsequently recovers.
  Otherwise use "accepted" at exactly 60000000000 ns elapsed (touching the
  level is allowed), "pending" earlier. No restart.
- bounds is [K-U, K+U] in contracts over the open-left, closed-right window
  (decision_time_ns - 30000000000, decision_time_ns]. K is the sum of
  side * qty, U the sum of unknown-side quantities. Use [0, 0] if empty.
  Compute this independently even when structure fails or is missing.
- tape is "buy" if the lower bound is positive, "sell" if the upper is
  negative, "flat" for [0, 0] with trades, "empty" without trades, and
  "uncertain" otherwise. An endpoint at zero cannot prove direction.
- finding is "no_attempt" for missing or unbroken, "failed_break" for
  failed, "wait" for pending. Only for accepted structure use "abstain"
  for empty, flat or uncertain tape. Otherwise use "agreement" if buy
  accompanies an upper break or sell a lower break, "conflict" for the
  opposite pairing. Preserve both components in all cases.
