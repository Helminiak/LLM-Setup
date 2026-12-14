# Q68 — Cost attribution with no double counting

[HYPOTHESIS] A trade's recorded cost is the sum of its recorded cost components, and each component belongs to exactly one cost bucket. A desk records a ledger of components tagged with bucket claims. Attribute every component to exactly one bucket so the buckets add to the total cost with no double counting, and reject any component claimed by both buckets.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `attribute(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `attribute` twice on fresh copies of each input in one process and compares both calls.

[OWNER] Input is a dict with the following keys. All numbers are integers. Lists may be unordered.

- `leg` is `"outright"` or `"calendar_spread"`; any other value is unknown.
- `closed_t` is the non-negative integer time at which the cost ledger is closed.
- `total_ticks` is the integer total cost in ticks recorded for the trade. It may be negative or zero.
- `components` is a list of `[comp_id, t, amount_ticks, buckets]` describing one recorded cost component: `comp_id` is a positive unique integer, `t >= 0` is the integer time at which the component is recorded, `amount_ticks` is a signed integer cost in ticks, and `buckets` is a list of bucket names drawn from `"commission"` and `"slippage"`. `buckets` may be empty and may repeat the same bucket.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. Convert a tick amount to cents with `tick_cents` for `leg`: outright 1250, calendar_spread 250.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "commission_ticks": int, "slippage_ticks": int, "residual_ticks": int, "commission_cents": int, "slippage_cents": int, "total_cents": int, "attributed": list}`. For each early return, every integer field is 0 and `attributed` is empty.

1. If `closed_t < 0`, or any component has `t < 0`, has `comp_id <= 0`, or repeats a `comp_id`, return status `"invalid"`.
2. If `leg` is neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"`.
3. If any component's `buckets` contains both `"commission"` and `"slippage"`, return status `"overlap"`. A single cost claimed by both buckets is double counting; it is rejected rather than split.
4. If any bucket in any component's `buckets` is neither `"commission"` nor `"slippage"`, return status `"unknown_bucket"`.
5. If any component has an empty `buckets` list, return status `"unclassified"`.
6. If any component has `t > closed_t`, return status `"late_component"`. A component recorded at `t == closed_t` is admissible; at `t == closed_t + 1` it is not.
7. If the sum of `amount_ticks` over all components does not equal `total_ticks`, return status `"imbalance"`.
8. Otherwise status is `"ok"`, and the attribution is reported:
   - A component resolves to one bucket: `"commission"` if its `buckets` contains `"commission"`, otherwise `"slippage"`. A repeated identical bucket in `buckets` is one bucket counted once; it is neither an overlap nor a second contribution.
   - `attributed` is `[[comp_id, bucket], ...]`: one entry for every input component, ascending by `comp_id`. No component is dropped and none appears twice.
   - `commission_ticks` is the sum of `amount_ticks` over components resolved to `"commission"`, each such component counted exactly once; `slippage_ticks` is the same sum over components resolved to `"slippage"`.
   - `residual_ticks` is `total_ticks - commission_ticks - slippage_ticks`.
   - `commission_cents = commission_ticks * tick_cents`; `slippage_cents = slippage_ticks * tick_cents`; `total_cents = total_ticks * tick_cents`.

[OWNER] `status` takes only `"invalid"`, `"unknown_leg"`, `"overlap"`, `"unknown_bucket"`, `"unclassified"`, `"late_component"`, `"imbalance"`, `"ok"`, with the precedence of the numbered rules above. On `"ok"`: `residual_ticks` is 0, `commission_ticks + slippage_ticks` equals `total_ticks`, and `commission_cents + slippage_cents` equals `total_cents` equals `total_ticks * tick_cents`. Every component therefore appears in exactly one bucket and is counted once, with no double counting. The result is independent of the order of `components` in the input.

## Provenance

[OWNER] No Q68 register row exists — the evidence register's Q-table has rows for Q01–Q20 only — so this task's reuse and gap are stated inline here rather than citing a nonexistent row. Reused directly: E03 `label_outcomes.py` — a round-trip cost is charged once (`COST = 1.0` tick) rather than twice, reused here as the rule that each component is charged to exactly one bucket once. E03 uses float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`), has no integer-cent accounting and no calendar-spread handling; the integer-cent arithmetic and the 1250/250 tick-to-cent split are therefore not drawn from E03 (they are owned here under `[OWNER]`/`[EXCHANGE]`). E02 `flow_engine.py` — every observation is stamped on the causal clock that produced it and evaluated point-in-time, reused here as the rule that each component's timestamp is checked against the ledger close time. E04 `aggregate.py` — definitions are frozen before validation or holdout data may be touched (`--i-have-frozen-the-definitions`), reused here as the rule that the attribution must reconcile to the recorded total from definitions stated in advance. No contribution is drawn from E01/E05 Flow.42 or E06 Flow.42 REA: those dossiers describe absorption, auction and structure components, not commission or slippage attribution, and no such component is asserted here.

[OWNER] Added here, and owned by this task rather than presented as market behaviour: the synthetic ledger-of-components contract, the closed-time admissibility rule (`t <= closed_t`), the closed status vocabulary with explicit precedence, the rule that a component claimed by both buckets is rejected, the exact-conservation arithmetic (`residual_ticks == 0` and commission plus slippage equals total), the integer-cent arithmetic and 1250/250 tick-to-cent economics (`[EXCHANGE]` factors, not an E03 capability), and the duplicate-identical-bucket rule that the same bucket is counted once. The exercise does not estimate a cost model, calibrate commission or slippage, or reproduce any vendor's cost accounting.

## Boundaries

[OWNER] All packets, components, times and totals are synthetic. No real licensed market data, execution record, marker corpus, discovery or holdout records are used. This task controls no orders or capital.
[EXCHANGE] ES point value, outright minimum tick and calendar-spread minimum tick follow the CME ES contract specification recorded in BASELINE.md; the tick-to-cent factors 1250 and 250 are derived from that table. No exchange rule about the size, sign, or composition of trading costs is asserted.
[VENDOR] No commercial cost-accounting model, Flow.42 component, TTW detector or Bookmap behaviour is asserted or approximated. No equivalence or superiority claim is made.
[EMPIRICAL] No measured commission, slippage or fee distribution is supplied; `total_ticks` and each `amount_ticks` are per-packet inputs, not calibrated constants.
[HYPOTHESIS] That a recorded trade cost decomposes additively into commission and slippage components, that every component belongs to exactly one bucket, and that a component claimed by both buckets is invalid are unvalidated premises of this synthetic exercise; the task grades only faithful accounting with no double counting and rejection of a component claimed twice.
