# OFEB-100 Q75 — what did a stop order actually do when the tape gapped?

## Provenance

- [OWNER] The Q75 entry in `ASSIGNMENT-MAP-Q41-Q100.md` asks for stop versus stop-limit behaviour
  under a gap, in the order-types-and-semantics domain. Nothing in the register fixes order-type
  semantics for us, so the graded contract is defined here and this task adds what the existing
  engineering does not do: an explicit decision procedure for an order whose trigger and limit are
  both inside a gap, with stated abstention when the tape cannot establish the answer.
- [OWNER] E02 supplies the trade-print model this assignment replays: `on_trade` in
  `/home/joe/DR100/program/ttw/engine/flow_engine.py` reads `price_level`, `size` and
  `aggressor_side`, maintains `last_lvl`, per-level volume and the session high/low, and groups one
  aggressor's prints with `execution_start` / `execution_end`. Q75 reuses that shape — an ordered
  tape of priced, sized prints — and adds the order and trigger state machine the engine does not
  have. Nothing is copied from the engine's stop-run proxy: that proxy infers stop activity from
  aggressor bursts, which is a different question from what a known order does.
- [EMPIRICAL] E08 measured, in one 5.9-hour Bookmap MBO session, that aggressor orders group
  `execution_start/end` over 391,764 orders averaging 3.7 prints, 25k of them with at least 10
  (`/home/joe/Documents/bookmap-orderflow-exporter*`, `/home/joe/repos/Bookmap`). One marketable
  order filling across several prints is therefore ordinary, not a modelling convenience; that
  measurement is why rule 3c lets a single order work through consecutive prints and why the
  average price is not assumed to be a printable price.
- [VENDOR] E01 and E05 are behavioural references only: `/home/joe/DR100/program/ttw/FLOW42-MATRIX.md`
  and `/home/joe/DR100/reports/flow42-rea-20261116/docs/THEORY_OF_OPERATION.md` describe components
  (VolLiqMeter, Native Stop Runs, Auction Engine) but neither publishes stop activation, gap-fill
  or limit-protection rules. E10's 66 vectors in
  `/home/joe/repos/rithmic-nt8-bridge/evidence/p1-rc2/vectors.json` all assert one behaviour — a
  malformed feed frame raises `SimProtocolException` and clears the instruments — so they say
  nothing about order submission, activation or price protection. No vendor behaviour is graded
  and no vendor output is an oracle here.
- [OWNER] Register rule 6 of `EVIDENCE-REGISTER.md` is respected explicitly: MBO carries no
  order-type flag, so this task never asks a candidate to identify a stop from the tape. The order
  is given in the payload as an order-entry record. What is graded is what a given order does.

## Boundaries

- [EXCHANGE] The ES outright minimum price fluctuation is 0.25 index points, recorded in
  `BASELINE.md` from the [CME ES contract specification](https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs).
  Prices in this task are hundredths of an index point, so the outright tick is 25 of those units
  and a price off that grid is not tradable. The $12.50 per-contract tick value, spread ticks
  (0.05) and all fee, margin and settlement economics are outside this task and are not graded.
- [OWNER] Trigger inclusion, gap behaviour, the fill-at-the-printing-price convention, the
  quantity sweep, the integer average, the abstention scope and the rejection rule below are
  synthetic contract terms defined here. Exchange matching, priority, stop-order protection and
  the treatment of a genuinely busted print are **not** claimed. A real venue may reject a
  wrong-side stop-limit at entry, elect not to fill a stop-limit that gaps through its limit, or
  bust an off-grid print; this task does not say which, it only fixes our contract.
- [OWNER] The four graded invariants are `no_entry_invalid_state`, `deterministic_limits`,
  `partial_fill_correctness` and `failsafe_on_stale_or_unknown`. They describe this scorer's
  contract, not a live risk system. The runner budget is 8192 candidate tokens and a 300-second
  check; the grader limits the candidate subprocess to 12 seconds.
- [VENDOR] Rithmic, NinjaTrader, Bookmap, Flow.42 and TTW order lifecycle, wire semantics,
  acknowledgement timing and stop-order protection are outside the input contract. Nothing here
  is evidence of their behaviour, and no assignment may cite this task as such.
- [EMPIRICAL] There is no measured fill distribution, no slippage study and no P&L in this task.
  `trigger_gap_ticks` and `slippage_cents` are exact arithmetic consequences of the supplied tape,
  not estimates. No marker data, discovery or holdout, is consumed.
- [HYPOTHESIS] Whether refusing to chase a gap with a stop-limit improves realised outcomes on ES
  is untested here. Only the outcomes implied by the stated rules are graded.
- [OWNER] The six mutants shipped with this task are author-written and each one violates a single
  rule; they are not the independent mutation that A3 requires, and that independent challenge
  remains outstanding. Their coverage is partial and stated exactly: the trigger comparison, the
  stop-limit limit test, wrong-side limit rejection, the off-tick rule, the print-size cap and the
  exclusive buy trigger. Rules carried only by cases, with no dedicated mutant, are: the empty-tape
  abstention, stopping at completion, the partial-versus-fill and unfilled-versus-untriggered
  classification, rule 5 arithmetic, validity outranking the tape, every sell-side comparison, and
  stop-limit accumulation across prints. The independent reviewer established that list; the earlier
  wording of this section claimed every declared rule had a mutant, which was not true.

## Candidate contract

[OWNER] Implement `evaluate_order(payload)`. It receives one working order and the prints that
were observed while it was working, and returns what happened to the order. There is no I/O, no
clock, no book and no execution report: the whole decision is a function of the payload.

[OWNER] Submit exactly one ```python fenced block containing the module and no other text.
Your function receives a dictionary of JSON-compatible values and must return a dictionary of
plain JSON values with only the keys below. Use integer arithmetic throughout — no floats, no
I/O, no network, no environment access, no subprocesses. Python built-ins and these
standard-library modules are available if needed: `collections`, `dataclasses`, `functools`,
`itertools`, `math`, `operator`, `statistics`, `typing`, `__future__`.

### Input schema

[OWNER] The payload has exactly three keys.

| Field | Type | Meaning |
|---|---|---|
| `instrument_tick_cents` | positive integer | price increment; `25` for an ES outright in this task's units |
| `order` | object | the order-entry record; see below |
| `tape` | list of print objects | the prints observed while the order worked; may be empty |

[OWNER] `order` has exactly five keys.

| Field | Type | Meaning |
|---|---|---|
| `order_type` | `"stop"` or `"stop_limit"` | whether the order carries a limit price |
| `side` | `"buy"` or `"sell"` | order direction, not aggressor side |
| `qty` | integer, 1 through 100 | contracts wanted |
| `trigger_cents` | integer, positive cents | activation price; an exact multiple of `instrument_tick_cents` |
| `limit_cents` | integer cents, or null | the limit for `"stop_limit"`, always null for `"stop"`; an exact multiple of `instrument_tick_cents` |

[OWNER] Each print has exactly four keys.

| Field | Type | Meaning |
|---|---|---|
| `seq` | integer, starts at 1, unique | tape position |
| `ts_ns` | integer, nonnegative | synthetic timestamp, non-decreasing in `seq` |
| `price_cents` | integer, positive cents | the price that traded |
| `size` | integer, at least 1 | contracts that traded |

[OWNER] The tape is given in increasing `seq` and the list order is the execution order. Inputs
meet this schema: no validation of types, ranges, ordering or tick alignment of `trigger_cents`
and `limit_cents` is required. `price_cents` is the one field that is **not** guaranteed to be on
the tick grid — a bad print can arrive, and rule 3a is what to do about it.

### Decision procedure

[OWNER] Apply these rules in order. A lower rule number always outranks a higher one, and rule 3a
outranks every rule after it.

1. **Order validity.** For `"stop_limit"`, the limit must be on the protected side of the trigger:
   a buy needs `limit_cents >= trigger_cents`, a sell needs `limit_cents <= trigger_cents`. An
   order that violates this is `"reject"` with reason `"invalid_limit"`, whatever the tape
   contains — including an empty tape. A limit equal to the trigger is valid. `"stop"` orders have
   no limit and cannot be rejected.
2. **Empty tape.** With no prints, neither a trigger nor the absence of one is established:
   `"abstain"` with reason `"empty_tape"`.
3. **Scan the tape in `seq` order.** For each print, in this order:
   - **3a. Tick reconciliation.** If `price_cents` is not an exact multiple of
     `instrument_tick_cents`, stop immediately: `"abstain"` with reason `"off_tick_print"`. Any
     fill already accumulated is discarded; an abstention is not a partial answer.
   - **3b. Activation.** If the order is not yet triggered and the print satisfies its trigger
     condition — `price_cents >= trigger_cents` for a buy, `price_cents <= trigger_cents` for a
     sell — the order triggers on this print. Both comparisons are inclusive. Record
     `trigger_seq`, `trigger_price_cents` and `trigger_gap_ticks` (rule 5).
   - **3c. Working.** Only if the order is triggered. A `"stop"` fills at every print. A
     `"stop_limit"` fills only at a print inside its limit: `price_cents <= limit_cents` for a buy,
     `price_cents >= limit_cents` for a sell, both inclusive; a print outside the limit is
     skipped and the order keeps working. The quantity this print fills is
     `min(size, qty - filled_so_far)`, and it fills at `price_cents` — the printing price, never
     the trigger and never the limit. Add the quantity and `quantity * price_cents` to the
     running fill and notional.
   - **3d. Completion.** If the filled quantity equals `qty`, stop scanning. No later print is
     read, so nothing after completion can change the answer — including an off-tick print.
4. **Classify.** A triggered order with a filled quantity equal to `qty` is `"fill"` with reason
   `"filled"`. A triggered order with some fill but less than `qty` when the tape ends is
   `"partial"` with reason `"partial_fill"`. A triggered order with no fill at all — only possible
   for a `"stop_limit"`, whose prints were all outside its limit — is `"unfilled"` with reason
   `"limit_blocked"`. An order whose trigger never fired is `"untriggered"` with reason
   `"not_triggered"`. A `"stop"` placed at the same trigger and side as a blocked `"stop_limit"`
   on the same tape has the same trigger fields and does fill; that is the whole difference the
   order type buys. Quantity that never filled is simply unreported: this task counts contracts
   and cents of notional, it charges no penalty for an unfilled contract and computes no P&L.
5. **Arithmetic.** `trigger_gap_ticks` is the trigger distance in whole ticks and is exact, never
   rounded: `(trigger_price_cents - trigger_cents) // instrument_tick_cents` for a buy and
   `(trigger_cents - trigger_price_cents) // instrument_tick_cents` for a sell; both are
   non-negative once the order has triggered. `notional_cents` is the sum of
   `quantity * price_cents` over fills. `avg_price_cents` is `notional_cents // filled_qty`,
   integer division truncating toward negative infinity; it is **not** rounded to the nearest cent
   or to the tick, so it can be a price that never printed. `slippage_cents` is the signed
   adverse difference between the notional that actually traded and the notional at the trigger
   price for the quantity that filled: `notional_cents - filled_qty * trigger_cents` for a buy,
   `filled_qty * trigger_cents - notional_cents` for a sell. It is positive when the gap cost
   money, negative when later prints in the sweep were better than the trigger, and it is never
   rounded.
6. **Output shape.** Return exactly the nine keys below. On `"reject"`, `"abstain"` and
   `"untriggered"` every trigger field is null and every fill field is zero or null. On
   `"unfilled"` the three trigger fields are set and the fill fields are zero or null.

### Output schema

| Key | Type | On reject / abstain / untriggered | On unfilled | On partial / fill |
|---|---|---|---|---|
| `action` | string | `"reject"`, `"abstain"` or `"untriggered"` | `"unfilled"` | `"partial"` or `"fill"` |
| `reason` | string | `"invalid_limit"`, `"empty_tape"`, `"off_tick_print"` or `"not_triggered"` | `"limit_blocked"` | `"partial_fill"` or `"filled"` |
| `trigger_seq` | integer or null | null | the triggering print's `seq` | the triggering print's `seq` |
| `trigger_price_cents` | integer or null | null | the triggering print's price | the triggering print's price |
| `trigger_gap_ticks` | integer or null | null | rule 5 | rule 5 |
| `filled_qty` | integer | 0 | 0 | 1 through `qty` |
| `notional_cents` | integer | 0 | 0 | sum of `quantity * price_cents` |
| `avg_price_cents` | integer or null | null | null | `notional_cents // filled_qty` |
| `slippage_cents` | integer or null | null | null | rule 5, signed |

[OWNER] The action and reason strings pair one to one, and there are exactly seven allowed
pairs: `"reject"`/`"invalid_limit"`, `"abstain"`/`"empty_tape"`, `"abstain"`/`"off_tick_print"`,
`"untriggered"`/`"not_triggered"`, `"unfilled"`/`"limit_blocked"`, `"partial"`/`"partial_fill"`,
`"fill"`/`"filled"`. No other string appears on any path, and no field is ever omitted.

### Worked example

[OWNER] Tick 25, buy stop-limit, `qty` 2, trigger 450025 (4500.25), limit 450100 (4501.00). The
tape is `(1, 449950, 3)`, `(2, 450400, 5)`, `(3, 450150, 1)`, `(4, 450100, 3)`. Print 1 does not
trigger. Print 2 is at or above the trigger, so the order triggers with `trigger_seq` 2,
`trigger_price_cents` 450400 and `trigger_gap_ticks` 15, but 450400 is above the limit, so nothing
fills. Print 3 is still above the limit. Print 4 equals the limit and fills 2 contracts at
450100. The answer is `"fill"` / `"filled"`, `filled_qty` 2, `notional_cents` 900200,
`avg_price_cents` 450100, `slippage_cents` 150. Replacing the order with a plain buy stop at the
same trigger would fill 2 at 450400: `notional_cents` 900800, `avg_price_cents` 450400,
`slippage_cents` 750. That substitution is the decision this assignment tests.

## Grading

[OWNER] The grader imports your module in an isolated subprocess and calls `evaluate_order` twice
in the same process for each case, sending the identical request both times. Both returned results
are scored against the same expected result; no call is a warm-up and no result is discarded. A
result must have exactly the nine keys above; a missing or extra key is a contract failure, not a
near miss.
