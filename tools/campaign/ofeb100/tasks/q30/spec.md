# q30 — Isolate the risk gate

[OWNER] Implement `contain(data)` for a system with one market feed handler, one risk gate, and one order router. The feed handler supplies observations. The gate is the sole authority for new exposure. The router owns execution handling, cancellation of working entries when degraded, and continuity of existing reduce-only protection. Return a deterministic operating decision for one account and one outright ES contract. The function has no side effects.

[OWNER] Submit your entire answer as one ```python fenced block containing a module defining `contain(data)`. Use integer arithmetic. Inputs are valid built-in JSON values. Return built-in dictionaries, lists, integers and nulls (`None` in Python), with strings limited to the status vocabulary below. The grader passes fresh equivalent inputs twice in one process and checks both returned values. The implementation must run offline with no file, process or environment access. If used, imports are limited to `collections`, `dataclasses`, `fractions`, `functools`, `itertools`, `math`, `operator` and `typing`.

## Inputs

[OWNER] `data` contains integer `decision_time_ns`, `market_max_age_ns` (positive), `fee_cents` (nonnegative cents per contract executed), `gate_up` (0 or 1), `request_qty` (positive contracts of new exposure), and `permit_qty` (nonnegative contracts authorised for this request while the gate is up). When the gate is down, a retained permit has no effect. No partial grant is allowed. Prices are integer outright ticks relative to a common reference.

[OWNER] `preexisting_entry_ids` contains distinct integer IDs of potentially working entry orders immediately before the report window. A cancel request is only a request. Keep an entry in the working set until a visible cancel acknowledgement or a fill with zero remaining quantity. A partial fill retains the entry, and even a late-received fill for a canceled ID still changes accounting.

[OWNER] `stop` is the router's confirmed current protection at the decision, independently available during a risk gate outage, or null. A supplied stop is already working, reduce-only, and has integer `id`, `side` (1 buy, −1 sell), positive `leaves`, and `stop_ticks`. Its ID differs from entry IDs. When the account is nonflat, its side is opposite the position. Its remaining quantity can exceed the position because it is reduce-only. Preserve the supplied stop without modification on every path.

[OWNER] `records` is a delivery list, possibly out of sequence. Classify each record by `kind` first. The kinds and their fields beyond `kind`, `event_time_ns`, and `recv_time_ns` are:

| Kind | Additional fields and interpretation |
|---|---|
| `market` | `price_ticks`. An observation is usable when received by the decision and its event age is in the inclusive range 0 through `market_max_age_ns`. Select the greatest usable event time, then the greatest receipt time, then the later list item. |
| `fill` | `seq`, `id`, `side` (1 buy, −1 sell), positive `qty`, `price_ticks`, and nonnegative `leaves`. A fill updates inventory even if it concerns an unlisted ID. |
| `cancel_ack` | `seq`, `id`. Remove the indicated entry ID if it is in the working set. |
| `halt` | `seq`. This authoritative control inhibits operation. |
| `release` | `seq`. This authoritative control clears inhibition. |

[OWNER] For every kind, include only records with `recv_time_ns <= decision_time_ns`. Execution reports and controls have no event-age cutoff. Their positive `seq` shares one sequence space. Process one copy per sequence in ascending sequence order. Repeated deliveries have identical business fields including event time, and may have different receipt times. Sequences need not be consecutive. The journal starts flat and released and supplies every account execution through the decision. A halt persists until a release in sequence order. Neither healthy components nor a fresh market observation clear a halt.

## Return value

[OWNER] Return exactly these keys:

- `status` is chosen in this order. Use `halted` when inhibition is active, `gate_unavailable` when the gate is down, `market_unknown` when no usable market observation exists, and `ready` otherwise.
- `route_entry_qty` is the entire request when status is `ready` and `request_qty <= permit_qty`. Otherwise it is zero.
- `working_entry_ids` is the ascending list of preexisting entry IDs remaining after authoritative reports. `cancel_entry_ids` is that same list when status is degraded (any status other than `ready`), or an empty list when ready. There is no cancellation of a stop. Both lists are empty when there are no remaining entries.
- `preserve_stop` is the current `stop` dictionary as supplied, or null if absent.
- `covered_qty` is the smaller of the absolute position and the stop's leaves, or zero without a stop. `uncovered_qty` is the absolute position minus covered quantity.
- `stop_stress_loss_cents` is zero when flat. For a nonflat position it is null if any quantity is uncovered or the mark is unknown. Otherwise let `s` be the sign of the position and `stress_ticks = stop_ticks - s`. Return `covered_qty * (max(0, s * (mark_ticks - stress_ticks)) * 1250 + fee_cents)`. This is an owner-defined adverse stop scenario with one tick of slippage and an exit fee, alongside the separately reported actual costs. Actual gap loss is outside the scenario.
- `accounting` is the dictionary below. Account for every visible distinct fill in every operating status.

[OWNER] For accounting, match fills against opposite inventory in FIFO order. Any remainder opens a new lot in the fill direction. Executing `q` contracts against a lot signed `s` contributes `s * q * (fill_ticks - lot_ticks) * 1250` realised gross cents. A mark contributes `s * q * (mark_ticks - lot_ticks) * 1250` for each remaining lot. Each distinct fill charges `qty * fee_cents` once. Return exactly:

- `position_qty` signed open contracts, zero when flat.
- `avg_entry_ticks` as the reduced rational pair `[numerator, positive_denominator]` of the quantity-weighted entry tick of open lots, or null when flat. This pair is a ratio.
- `gross_realized_cents`, `gross_unrealized_cents`, `costs_cents`, and `net_pnl_cents`. Flat unrealised is zero even without a mark. For open inventory without a usable mark, unrealised and net are null. Otherwise net equals realised plus unrealised minus costs. Empty fills yield zero position, realised, unrealised, costs and net.

## Provenance

- [OWNER] E02, `evidence/flow_engine.py`, `Engine.emit` and `feed`, provides the market observation and signal-producer boundary reused here. This exercise adds an independent exposure gate and an outage operating decision.
- [VENDOR] E06 via E05, `evidence/THEORY_OF_OPERATION.md`, “What the product is” and pipeline step 6, document published context consumed by other indicators. E01, `evidence/FLOW42-MATRIX.md`, “VolDrive”, documents its signal gate chain. These are behavioural references for signal consumers. Trade authorisation and stop continuity are owner-defined.
- [OWNER] E10 identifies the bridge lifecycle evidence in the register. The original vectors are absent from the packet. The exercise adopts an explicit owner event model with acknowledged cancellations and authoritative fills.
- [OWNER] The evidence register defines rows for Q01–Q20 only; Q30 has no register row. Reuse and gap are stated inline here.

## Boundaries

- [EXCHANGE] The outright ES tick is 1250 cents per contract, and a calendar-spread tick is 250 cents per spread. Only outrights appear here. See the ES table and CME specification cited in `BASELINE.md`.
- [VENDOR] Actual bridge wire fields, vendor heartbeat timeouts and venue-specific stop hosting and reduce-only mechanics are outside scoring.
- [OWNER] Risk-critical invariants are `no_unauthorized_size_increase` (gate reachable and whole request within permit for routing when market and control are eligible), `failsafe_on_stale_or_unknown` (explicit degraded state, continued stop protection and a separate cancellation path for entries), and `emergency_inhibition` (halt persists until an authoritative release). Score requires every case. Token budget 8192. Grader timeout 300 seconds.
- [OWNER] All outages, latencies, fills and stop stress assumptions in the fixtures are synthetic fixture design choices. The exercise makes no measured empirical claim.
- [HYPOTHESIS] Live stop survival for a specific venue or deployment needs separate evidence and is outside scoring.
