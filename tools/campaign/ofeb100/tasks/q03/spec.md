# Q03 Absorption from a causal evidence window

[OWNER] Implement `classify(case)` to test an explicitly defined absorption predicate at one
resting side and price. The predicate combines aggressive execution, resting size, replenishment
and quote response using only evidence received by the decision cutoff.

## Candidate contract

[OWNER] Return exactly one fenced ```python block containing your module, with the closing fence on
its own line. The entire response must consist of that block and optional surrounding whitespace.
Define `classify(case)`. The grader passes a decoded JSON object and expects plain JSON-shaped
Python values (dict with string keys, list, str, int, None). Do not read files or the environment,
access the network, spawn processes, or perform other external I/O. The module runs in an isolated
Python subprocess. Use pure Python or the following standard-library modules if needed: `bisect`,
`collections`, `dataclasses`, `enum`, `functools`, `heapq`, `itertools`, `operator`, `typing`. Use these for ordinary computation. The grader
disallows reflective interpreter access and attribute-based string formatting. Use f-strings
if needed.

[OWNER] Use integer arithmetic throughout. Prices are integer ticks relative to a synthetic
reference price of 0, quantities are integer contracts, and money is outside this task. Integers can
exceed the range of exact binary64 integer representation. Float literals, float conversion and true
division are disallowed. Timestamps and sequences are also integers.

[OWNER] Input keys:
- `window_start_ns` and `window_end_ns` are the inclusive source-time bounds of the evidence
  window. `decision_time_ns` is the inclusive receive-time cutoff. All are UTC epoch nanoseconds
  and satisfy start < end <= decision.
- `sessions` contains objects with string `session` and nonoverlapping half-open UTC epoch
  nanosecond boundaries `open_ns` and `close_ns`. The start, end and decision must all lie in the
  same session. Use the supplied boundaries, including any UTC offset changes.
- `side` is `ask` or `bid`, and `level_ticks` is the resting price to evaluate. Buy aggression
  targets the ask with sign +1. Sell aggression targets the bid with sign -1.
- `thresholds` contains positive `min_aggressive_qty`, `min_resting_qty`, `min_replenished_qty`
  and `min_retreat_ticks`, and nonnegative `max_adverse_ticks`.
- `events` contains records in arbitrary list order. Each has `session`, `kind`, `event_time_ns`
  and `recv_time_ns`, with source time no later than receive time. Only records for the selected
  session received at or before the cutoff are eligible.

[OWNER] An `anchor` at exactly the window start reports `through_seq >= 0` and nonnegative
`displayed_qty` at the target level immediately before the window, including before any incremental
event at the same timestamp. A `seal` at exactly the window end reports `through_seq` through the
last incremental record at or before the end in that session, including any record at the endpoint.
Anchors and seals do not consume sequence numbers. For a given session and timestamp, repeated
records of each marker kind agree. A later anchor can support a new window but cannot replace the
required start anchor of an earlier window.

[OWNER] Require every sequence from anchor watermark + 1 through seal watermark, inclusive, with
record source time inside the window. Sequence numbers for incremental records start at 1 and are
nondecreasing in source time within the session; processing follows sequence order even when times
tie or receipts arrive out of order. Retransmissions share a `seq` and identical payload but may
have different receive times. Apply each sequence once. A later-received retransmission may fill a
hole only once it is eligible. Ignore increments outside the certified range.

[OWNER] Increment types (all carry `seq`):
- `add` and `cancel` each carry positive `qty` at the target side and level. Their quantities
  increase and decrease the displayed quantity respectively.
- `trade` carries a unique string `trade_id`, `price_ticks`, positive `qty` and `aggressor`
  equal to `buy`, `sell` or `unknown`. At the target price, a trade of the target direction
  subtracts from displayed quantity. An opposite-direction trade or a trade at another price does
  not affect the target's displayed quantity. A positive unknown-direction trade at the target
  price is ambiguous.
- `correct` carries a `trade_id` from an earlier trade in the certified sequence range and
  nonnegative replacement `qty`. Use the last eligible correction per trade, in sequence order,
  as its total quantity at the original trade position. Zero busts the trade. Corrections change
  neither direction nor price and have no direct depth effect. Ignore corrections outside the
  certified range, including those after the window.
- `quote` carries `price_ticks` for the best displayed price on the selected side. It supplies
  price response without changing target depth. The feed does not require an update on every trade.
  Use quote records strictly after the first positive target-direction trade in sequence order.

[OWNER] After transport checks, resolve corrections first. If any positive target-price trade
still has unknown direction, abstain. Otherwise replay the tape from the starting displayed
quantity. Record displayed size immediately before the first positive target-direction trade.
During replay, maintain a balance of aggressive execution not yet matched by subsequent adds.
Each positive target-direction trade adds its revised quantity to this balance. Each subsequent
add matches `min(add qty, balance)`, lowers the balance by the matched amount, and increases
replenished quantity by the same amount. Add the full add quantity to displayed size. Cancels
reduce displayed size without affecting the balance. Matched quantities are an accounting measure
and are never reused. Abstain if any replayed event makes displayed quantity negative.

[OWNER] With a first hit and at least one later quote, let each signed displacement be
`sign * (quote_ticks - level_ticks)`. The maximum adverse excursion is the maximum of zero and
all such displacements. Retreat is the negated displacement of the last such quote. Both are in
ticks. Ignore pre-hit quotes, even if they occur at the same timestamp as the first hit.

[OWNER] Return exactly `{"label": ..., "reason": ..., "metrics": ...}`. Evaluate abstention reasons
in this priority order. For every abstention use label `ABSTAIN` and null (`None`) metrics:
1. `session_boundary` if start, end and decision are not contained in one session.
2. `missing_anchor` if the matching eligible start anchor is absent.
3. `unsealed_window` if the matching eligible end seal is absent.
4. `sequence_gap` if the seal watermark precedes the anchor watermark or any required sequence is
   absent or outside the window.
5. `unknown_aggressor` if a positive corrected target-price trade has unknown direction.
6. `depth_underflow` if replay makes target depth negative.
7. `no_post_hit_quote` if there is a positive target-direction trade but no later in-window quote.

[OWNER] For every other result, `metrics` has exactly these keys:
- `aggressive_qty`: total positive corrected quantity executed in the target direction at the level.
- `resting_qty_at_first_hit`: displayed contracts immediately before the first such trade, or null
  if there was no such trade.
- `replenished_qty`: sum of matched subsequent adds.
- `adverse_ticks` and `retreat_ticks`: the computed price response, both null if there was no hit.

[OWNER] In order, return label `NO_ABSORPTION` with the first applicable reason:
`no_execution` when there is no hit, `low_aggressive_qty` below the aggressive minimum,
`low_resting_qty` below the resting minimum, `low_replenished_qty` below the replenishment
minimum, `adverse_excursion` above the adverse maximum, or `insufficient_retreat` below the
retreat minimum. If all gates pass, use label `ABSORPTION` and reason `thresholds_met`.
Equality passes every threshold.

[OWNER] All records and thresholds define a synthetic evidence contract. The source specification
for live aggressor flags, depth attribution and recovery completeness is unavailable here. The
predicate identifies only the benchmark pattern. It cannot identify hidden order ownership or
distinguish same-participant refills from other participants' adds.

[HYPOTHESIS] Whether this pattern predicts continuation or reversal, or is economically useful in
ES, is unvalidated and is outside grading.

## Acceptance

[OWNER] This is a non-risk-critical code task with an 8192-token completion budget and a 300-second
grader budget. Each mandatory case compares the complete result, including exact Python integer
types. Cases cover both sides, exact gate boundaries, ambiguous direction, late evidence, sequence
breaks and recovery, corrections, missing response, session boundaries and precise tick arithmetic.
Case expectations are fixed independently of the reference.

## Provenance

- E01 Flow.42 / DR100 / Bookmap / TTW comparison matrix: AbsorptionMap is PARTIAL; used as a behavioural reference for absorption ingredients only, not mathematical ground truth.
- E02 `flow_engine.py`: the causal order-flow engine and its absorption detection provide the event model and the absorption ingredients reused here: aggressive execution, resting depth, replenishment and price response.
- E06 Flow42 REA series: AbsorptionMap signals and published absorption plots are cited as behavioural reference only; the staged warning -> candidate -> confirmed scoring is Flow42 behaviour that is not verified here and is declared outside the graded interface.
- E07 Flow.42 telemetry corpus: 131 absorption markers (55 discovery / 74 held-out) establish that absorption markers exist for out-of-sample testing; no holdout marker may inform fixtures or thresholds.
- Register deviation recorded: the q03 register binding requires percentiled volume gates; this synthetic benchmark uses absolute case-supplied integer thresholds instead, so no threshold is represented as a Flow42 percentile gate or as E01/E06 behaviour.
- The staged warning -> candidate -> confirmed scoring is Flow42 behaviour we have not verified and is outside the graded interface.

## Boundaries

- `[OWNER]` The causal evidence window, sequence certification, replay accounting, exact integer thresholds, abstention vocabulary and gate precedence are defined by this specification.
- `[VENDOR]` Flow42/Bookmap/TTW absorption displays are behavioural references only; no vendor implementation, staged scoring or hidden order ownership is graded.
- `[EMPIRICAL]` E07 establishes marker counts and the discovery/holdout split only; no threshold is calibrated from holdout data.
- `[HYPOTHESIS]` Whether absorption predicts continuation or reversal, or is economically useful, is unvalidated and outside grading.
