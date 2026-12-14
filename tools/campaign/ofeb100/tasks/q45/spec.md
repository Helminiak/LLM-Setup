# Q45 — realised versus implied divergence

## Objective

Implement `assess(payload: dict) -> dict` in the single Python fenced block requested by
`task.json`. The function measures whether the realised variance of the causal trade tape is
at least a configured multiple of the tape's supplied one-step implied-move variance budget.
It is a measurement/abstention task, not a claim that divergence predicts a profitable trade.

## Provenance

- `E02` (`evidence/flow_engine.py`) is reused for the point-in-time principle: the engine emits
  records using only information available at their timestamp, represents price levels in ticks,
  and keeps regime calculations in a single pass. The assignment applies that causality rule to
  a smaller synthetic tape contract.
- `E03` (`evidence/label_outcomes.py`) is used as a behavioural reference for separating the
  signal-time measurement pass from any later outcome labelling. No forward outcome is part of
  this assignment.
- `E04` (`evidence/aggregate.py`) is used as a methodological reference for fixed definitions and
  integer-safe, explicitly declared comparison rules; this task does not claim a statistical edge
  or run its bootstrap/BH screen.
- `evidence/FLOW42-MATRIX.md` records volatility-related commercial coverage as partial/custom,
  and `evidence/THEORY_OF_OPERATION.md` records Flow42 context outputs as behavioural reference
  material. Neither is used as mathematical ground truth here.
- The q45 addition is an owner-defined synthetic contract: the tape row's
  `implied_move_ticks` is a supplied one-step implied-move budget. There is no claim that this
  field is a vendor option-implied-volatility wire field.

## Boundaries

- `[EXCHANGE]` ES prices are represented as integer ticks. The assignment uses only tick
  differences and squared tick counts; it does not invent an exchange tag or option convention.
- `[VENDOR]` The cited Flow42/TTW material is only a behavioural reference, with no asserted
  equivalence to this API. The local evidence does not establish a vendor implied-volatility
  field.
- `[OWNER]` The input schema, causal availability rule, age filter, duplicate policy, variance
  comparison, status vocabulary, and abstention policy below are requirements of this task.
- `[EMPIRICAL]` The local DR100 report says the available pilot evidence is not significant and
  concludes that a measurement method exists rather than a ranked edge. The grader therefore
  checks measurement integrity, not profitability or predictive superiority.
- `[HYPOTHESIS]` Whether realised-versus-implied divergence predicts continuation, reversal, or
  any trade outcome is outside the scored interface and must not be asserted by the candidate.

## Input contract

The function receives one dictionary with these integer fields:

```
decision_time_ns, max_market_age_ns, min_intervals,
divergence_num, divergence_den, observations
```

`observations` is a list of dictionaries. Each row has integer fields
`event_time_ns`, `recv_time_ns`, `price_tick`, and `implied_move_ticks`.
`event_time_ns <= recv_time_ns` is required. `price_tick` may be any integer. The implied move
must be a non-negative integer. All time and threshold fields are positive integers, except that
`min_intervals` is at least 1. Booleans and floats are not valid integer fields.

A row is a causal market observation exactly when all of the following hold:

1. `event_time_ns <= decision_time_ns` and `recv_time_ns <= decision_time_ns`;
2. `decision_time_ns - event_time_ns <= max_market_age_ns`;
3. its fields satisfy the row type and sign rules above.

Rows received after the decision, with event time after the decision, or older than the maximum
age are ignored as market data. This age filter applies only to market observations in this API;
there are no execution reports or emergency-control events in the input.

Sort retained rows by `event_time_ns`. Exact repeats at one event time are one observation. Rows
sharing an event time that disagree in `price_tick` or `implied_move_ticks` are conflicting market
observations and force abstention. For an otherwise identical repeated measurement, the earliest
`recv_time_ns` is retained. No ordering in the input list may affect the result.

For each adjacent retained pair `(a, b)`, the realised one-step variance contribution is
`(b.price_tick - a.price_tick)²`, and the implied contribution is `a.implied_move_ticks²`. The first row's implied budget therefore governs the next observed move.
The sums are named `realised_var_ticks2` and `implied_var_ticks2`. There is no annualisation or
float conversion. The number of intervals is the number of adjacent pairs.

The exact divergence test is:

```
realised_var_ticks2 * divergence_den >= implied_var_ticks2 * divergence_num
```

The threshold is inclusive. `divergence_num` and `divergence_den` are positive integers and are
not reduced or rounded.

## Output contract and precedence

Return exactly a dictionary with these fields and no other fields:

```
status: one of "divergence", "aligned", "abstain"
reason: one of "realised_above_implied", "within_implied",
        "insufficient_intervals", "no_causal_observations",
        "conflicting_market_observations", "invalid_observation"
realised_var_ticks2: non-negative integer
implied_var_ticks2: non-negative integer
intervals: non-negative integer
used_event_times_ns: list of integers
```

Precedence is deterministic. First, a conflicting duplicate yields
`status="abstain"`, `reason="conflicting_market_observations"`. Next, any row that is within
the decision/age scope but violates the row type, sign, or `event_time_ns <= recv_time_ns`
constraint yields `status="abstain"`, `reason="invalid_observation"`. Then zero retained rows
yield `status="abstain"`, `reason="no_causal_observations"`. Fewer than `min_intervals` adjacent
pairs yield `status="abstain"`, `reason="insufficient_intervals"`. For an abstention, all three
numeric result fields are zero and `used_event_times_ns` is the sorted retained event-time list
(or the empty list when no retained rows exist). Otherwise, use the computed sums and sorted
event-time list; the inclusive comparison yields either `divergence`/`realised_above_implied` or
`aligned`/`within_implied`.

The candidate must not read files, the network, the environment, or use floating-point arithmetic.
The candidate answer is exactly one ` ```python ` fenced block defining `assess`.

