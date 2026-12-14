# Q67 — Did execution change the sign of a closed trade?

## Provenance

[OWNER] No evidence-register Q-row exists for Q67: the register's assignment
table (EVIDENCE-REGISTER.md section 2) has rows for Q01–Q20 only, and no row is
invented for Q67; reuse and gap are stated inline here. Reuse the separation of
point-in-time signals from later outcomes in E02 (`flow_engine.py`, emit) and
the direction-signed move and one-tick round-trip allowance in E03
(`label_outcomes.py`, outcome, COST) as discipline only. E03 models entries and
exits in float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and has no
integer-cent accounting or calendar-spread handling; here actual fills replace
simulation, so omit its entry slip and barrier rules, and integer-cent
arithmetic plus the 1250-cent tick value are `[OWNER]`/`[EXCHANGE]` campaign
rules, never an E03 capability. The gap is that no existing artifact attributes
realised PnL between signal and execution; the new requirement is a same-size
counterfactual at two frozen decision marks, with explicit abstention when a
mark cannot be reconstructed.

## Boundaries

[EXCHANGE] ES outright tick value is 1250 cents per contract per BASELINE.md
and [CME ES specifications](https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs).
[OWNER] Everything below is a synthetic reporting contract. Positions are
already flat. Unrealised P&L and remaining position risk are both zero and
need no output. There is no order authority or capital control.
[VENDOR] E01 (evidence/FLOW42-MATRIX.md) is background only. No commercial
signal behaviour, feed format or execution timing is assumed.
[EMPIRICAL] No measured edge, marker data or calibration is used.
[HYPOTHESIS] Whether the decision marks were executable and whether a
signal predicts future profits remain unknown. This decomposition measures
a difference against a benchmark, without assigning causal blame or
testing statistical significance (E04).

## Submission and input [OWNER]

Return only one fenced ```python block containing a Python module defining
attribute(trade). Use builtins only, no imports, I/O, environment access,
processes or exits. Use exact integer arithmetic throughout. Repeated calls
in one process with fresh copies must return the same answer.

One valid trade dictionary has exactly these fields.

* direction is 1 for long or -1 for short. requested is positive intended
  contracts. The unfilled balance was cancelled.
* entry and exit are separate dictionaries, each with decision_time_ns
  and a possibly empty marks list. Each mark has event_time_ns, recv_time_ns
  and price. All times are nonnegative integer nanoseconds on one clock,
  event <= receipt. Prices are integer ES outright ticks relative to a
  common fixed origin. Lists may be unordered.
* fills is the complete final list of authoritative execution reports in
  arbitrary order. Each has integer id, leg ("entry" or "exit"), positive
  integer qty, price, event_time_ns and recv_time_ns. Same id means an
  identical retransmission anywhere in the trade. Different ids always
  count separately. After deduplication each leg totals the same positive
  quantity q <= requested. All entries precede exits in event time.
  Apply every distinct fill regardless of receipt delay. No corrections.

## Scoring contract [OWNER]

For each leg independently take only marks received by its decision
(inclusive) with event age at decision at most 100 ns (inclusive).
Maximise (event_time_ns, recv_time_ns) lexicographically. Ties have the
same price. Do not substitute a fill or a later revision for a missing mark.

Return exactly one dict with all keys below. All amounts are signed integer
cents except cost_cents which is a positive charge. No extra keys.

* qty = q. gross_cents = direction × 1250 × (sum of exit qty × price
  minus sum of entry qty × price). Never round an average.
* cost_cents = 1250 × q, the single fixed allowance applied equally to
  both paths. No other fee or slippage deduction. net_cents = gross_cents
  minus cost_cents, the realised result under this cost convention.
* signal_cents = direction × 1250 × q × (exit mark minus entry mark)
  minus cost_cents. Use only closed size, excluding missed opportunity.
* execution_cents = net_cents minus signal_cents. Positive means improvement.
* effect compares net_cents with signal_cents. If their signs differ
  (zero is its own sign), use "rescued" for an increase or "eroded" for
  a decrease. Otherwise use "helped" for an increase, "hurt" for a
  decrease, "neutral" for equality.
* Missing evidence overrides all effect rules. Set signal_cents and
  execution_cents to None and effect to "missing_entry" if no eligible
  entry mark, otherwise "missing_exit" if no eligible exit mark. Keep
  qty, gross_cents, cost_cents and net_cents intact.

For example, a two-contract long with marks 100 and 103 and actual fills
both ways at 101 has gross 0, cost 2500, net -2500, signal 5000 and
execution -7500 cents. Its effect is "eroded".
