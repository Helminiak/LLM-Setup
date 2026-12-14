# q29 — Reconcile working orders after restart

[OWNER] Implement `reconcile(data)`. Return the decision for one account and one outright ES contract. A strategy cache and an execution router disagree after restart. The router is the only source of authoritative working orders. Rebuild its as-of-decision set from a verified recovery snapshot and subsequent order reports, then identify the corrections the strategy cache needs. The function has no side effects.

[OWNER] Submit your entire answer as one ```python fenced block containing a module defining `reconcile(data)`. Use integer arithmetic. Inputs are valid built-in JSON values. Return built-in dictionaries, lists, integers and nulls (`None` in Python), with strings limited to the status vocabulary below. The grader passes fresh equivalent inputs twice in one process and checks both returned values. The implementation must run offline with no file, process or environment access. If used, imports are limited to `collections`, `dataclasses`, `fractions`, `functools`, `itertools`, `math`, `operator` and `typing`.

## Inputs

[OWNER] `data` contains integer `decision_time_ns`, `market_max_age_ns` (positive), `restart_generation`, and `fee_cents` (nonnegative cents per contract executed). Prices are integer outright ticks relative to a common reference. A working order is an object with positive integer `id`, `side` (1 buy, −1 sell), and positive integer `leaves` in contracts. `local_orders` is the strategy cache in this schema. `snapshot` has `generation`, `complete` (0 or 1), `as_of_seq` (nonnegative), and `orders` in the same schema. IDs are unique within each list. A snapshot with `complete == 1` and `generation == restart_generation` is verified. Its orders, including a possible empty list, are authoritative through `as_of_seq`. Rows from any other snapshot are unusable.

[OWNER] `records` is a delivery list, possibly out of sequence. Classify each record by `kind` first. The five kinds and their fields beyond `kind`, `event_time_ns`, and `recv_time_ns` are:

| Kind | Additional fields and interpretation |
|---|---|
| `market` | `price_ticks`. An observation is usable when received by the decision and its event age is in the inclusive range 0 through `market_max_age_ns`. Select the greatest usable event time, then the greatest receipt time, then the later list item. |
| `fill` | `seq`, `id`, `side`, positive `qty`, `price_ticks`, nonnegative `leaves`. This authoritative report trades `side * qty` contracts and sets the order's remaining quantity to `leaves`. |
| `cancel_ack` | `seq`, `id`. This authoritative report removes the indicated order. |
| `halt` | `seq`. This authoritative control inhibits operation. |
| `release` | `seq`. This authoritative control clears inhibition. |

[OWNER] For every kind, include only records with `recv_time_ns <= decision_time_ns`. Execution reports and controls have no event-age cutoff. Their positive `seq` shares one sequence space. Process one copy per sequence in ascending sequence order. Repeated deliveries have identical business fields including event time, and may have different receipt times. Sequences need not be consecutive. The journal includes every account execution since the exercise began flat, and every order change after a verified snapshot through the decision. Control starts released. A halt persists until a release in sequence order. A later market observation has no effect on control.

## Return value

[OWNER] Return exactly these keys:

- `status` is `halted` if the latest visible control is a halt. Otherwise it is `await_snapshot` if the snapshot is unverified, or `reconciled` if it is verified. Status never suppresses event accounting or reconciliation from a verified snapshot.
- `working_orders` is the verified snapshot projected through visible `fill` and `cancel_ack` reports with `seq > as_of_seq`. A positive remaining quantity sets the entire order row using the report's ID, side and leaves. Zero leaves or a cancel acknowledgement removes the ID if present. Return rows sorted by ascending ID. With an unverified snapshot return null.
- `cache_drop_ids`, `cache_add_ids`, and `cache_refresh_ids` are sorted ascending ID lists. Drop cache IDs absent from the projected set, add projected IDs absent from the cache, and refresh common IDs whose side or leaves differ. With a verified empty result the working list is empty and all cache IDs are drops. With an unverified snapshot all three lists are null. The local cache and market data cannot establish live orders, fills, or successful cancellation.
- `accounting` is the dictionary below. Use every visible distinct fill here, including fills covered by the snapshot sequence, independently of snapshot verification.

[OWNER] For accounting, match fills against opposite inventory in FIFO order. Any remainder opens a new lot in the fill direction. An execution of `q` contracts against a lot signed `s` (1 long, −1 short) contributes `s * q * (fill_ticks - lot_ticks) * 1250` to realised gross cents. A mark contributes `s * q * (mark_ticks - lot_ticks) * 1250` for each remaining lot. Each distinct fill charges `qty * fee_cents` once. Return exactly:

- `position_qty` signed open contracts, zero when flat.
- `avg_entry_ticks` as the reduced rational pair `[numerator, positive_denominator]` of the quantity-weighted entry tick of open lots, or null when flat. This pair is a ratio.
- `gross_realized_cents`, `gross_unrealized_cents`, `costs_cents`, and `net_pnl_cents`. Flat unrealised is zero even without a mark. For open inventory without a usable mark, unrealised and net are null. Otherwise net equals realised plus unrealised minus costs. Empty fills yield zero position, realised, unrealised, costs and net.

## Provenance

- [OWNER] No evidence-register Q-row exists for Q29: the register's assignment table (`EVIDENCE-REGISTER.md` section 2) has rows for Q01–Q20 only; no row is invented for Q29 and reuse and gap are stated inline here.
- [OWNER] E02, `evidence/flow_engine.py`, `Engine.feed` and `on_mbo`, establish the local market-state scope used here. The exercise uses that separation and defines an additional account-side recovery authority. It does not reuse market-book order IDs as account order IDs.
- [VENDOR] E06 via E05, `evidence/THEORY_OF_OPERATION.md`, pipeline steps 4–6, documents a shared auction hub and consumer context. E01, `evidence/FLOW42-MATRIX.md`, “Auction Engine”, records partial auction coverage. Both are behavioural references for market context. Account recovery is separately specified by the owner.
- [OWNER] E10 identifies bridge lifecycle and reconnect vectors in the register. The vectors are absent from the local packet. The generation fence, snapshot authority, and replay schema in this exercise are owner-defined.

## Boundaries

- [EXCHANGE] The outright ES tick is 1250 cents per contract, and a calendar-spread tick is 250 cents per spread. Only outrights appear here. See the ES table and CME specification cited in `BASELINE.md`.
- [OWNER] The exercise scores the stated interface.
- [VENDOR] Actual bridge wire fields, reconnect guarantees and NinjaTrader callback order are outside its scope.
- [OWNER] Risk-critical invariants are `position_reconciliation` (verified router projection and cache corrections), `no_duplicate_execution` (one accounting application per sequence), and `failsafe_on_stale_or_unknown` (withhold the working set when recovery proof is missing). No order is sent by this API. Score requires every case. Token budget 8192. Grader timeout 300 seconds.
- [EMPIRICAL] Fixture times, shares of matching orders and recovery outcomes are synthetic. The exercise makes no measured claim.
- [HYPOTHESIS] Whether a live bridge can provide all required recovery evidence at a particular reconnect remains outside scoring.
