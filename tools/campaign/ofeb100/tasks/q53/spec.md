# Q53 — Participation-rate scheduling under a volume forecast

## Provenance

| Assignment | Register evidence | Verified basis and gap |
|---|---|---|
| Q53, Stage 3 execution algorithms (`ASSIGNMENT-MAP-Q41-Q100.md`) | E02, E01, E05 | [OWNER] E02 (`evidence/flow_engine.py`, `Engine.on_trade` and `Engine.on_second`) supplies the design pattern of aggregating traded volume into time buckets and using only point-in-time information. The assignment reuses that pattern with synthetic forecast revisions. E02 measures trailing participation. The supplied artifacts provide no prospective parent-order scheduler. |

- [VENDOR] E01 (`evidence/FLOW42-MATRIX.md`, VolLiqMeter row) compares trailing aggressor volume and resting liquidity. E05 (`evidence/THEORY_OF_OPERATION.md`, pipeline steps 1–3) documents trade-driven volume profiles and rolling session stats. These are behavioural references for volume measurement.
- [OWNER] Q53 defines a forecast input, a per-bucket planning cap, and a deterministic allocation policy. Forecast versioning and freshness are synthetic input rules. No engine or commercial code is embedded in the assignment.

## Boundaries

- [OWNER] This offline planner allocates an unsigned remaining parent quantity across future buckets. Its outputs are quantities in a forecast-based plan. It has no order submission, allocation of fills, position or account state. Its scope is non-capital-critical.
- [EXCHANGE] Exchange session calendars, volume publication semantics and order rules are outside the scored interface.
- [VENDOR] Live forecast APIs, real feed ordering, vendor scheduling logic and broker order handling are outside the scored interface.
- [EMPIRICAL] Fixtures are entirely synthetic. No measured forecast calibration, real execution data, discovery markers or holdout markers are used.
- [HYPOTHESIS] Whether planned quantities can fill at the stated participation rate, or reduce market impact, requires execution evidence. These outcomes are outside the scored interface.

## Candidate contract

[OWNER] Answer with exactly one fenced `` ```python `` block containing a Python module defining `schedule(request)`. Use integer arithmetic and the supplied input. The grader imports your module in a subprocess, then calls `schedule` twice in that process with the same request and compares both returned plans with the same expected result. Both calls must return normally, the two results must be equal, and `schedule` must not carry state from one call into the next. Each call is an independent plan, including when request times or forecast versions agree. File, environment, network and process access are forbidden. Available standard-library imports are `__future__`, `bisect`, `collections`, `collections.abc`, `copy`, `functools`, `heapq`, `itertools`, `math`, `operator` and `typing`.

[OWNER] Requests have exactly these keys. Every numeric value is a Python integer in the range from `0` through `2**128 - 1` inclusive, subject to the field limits below. All times are nanoseconds on a common clock.

| Key | Input |
|---|---|
| `decision_time_ns` | Time at which the proposed plan is computed |
| `max_forecast_age_ns` | Nonnegative age limit for a usable forecast |
| `remaining_lots` | Nonnegative unsigned parent quantity still to be scheduled, in whole contracts |
| `participation_bps` | Maximum planned participation in basis points, from 0 to 10,000 inclusive |
| `bucket_starts_ns` | Strictly increasing list of 1–256 prospective bucket start times, each at or after the decision. This list fixes the planning horizon and the output order. |
| `forecasts` | List of up to 256 full snapshots in arbitrary order, all for these exact buckets |

[OWNER] Each snapshot has exactly `event_time_ns` (forecast publication time), `recv_time_ns` (local receipt time), nonnegative `revision`, and `volume_lots` (a list of nonnegative whole-contract external-market forecast volumes in bucket order). `event_time_ns <= recv_time_ns` always holds. All copies with the same `(event_time_ns, revision)` carry the same volumes. Different versions may arrive out of publication order. Quantities and timestamps may exceed `2**53`. Only inputs satisfying this contract are graded.

[OWNER] Apply these rules in order. They define the precedence of `status`.

1. Consider only snapshots with `recv_time_ns <= decision_time_ns`. If none are visible, return `forecast_missing`. Otherwise use the visible snapshot with greatest `(event_time_ns, revision)` in lexicographic order. A receipt at the decision is eligible. Receipt order and input order do not determine version priority.
2. If `decision_time_ns - event_time_ns > max_forecast_age_ns` for the selected snapshot, return `forecast_stale`. Exact maximum age is eligible. On `forecast_missing` or `forecast_stale`, return zero in every capacity and schedule bucket, and return the full `remaining_lots` as `unscheduled_lots`. Eligibility and freshness are evaluated even when `remaining_lots` is zero.
3. For each bucket `i`, compute `capacity[i] = (volume_lots[i] * participation_bps) // 10000`. Round down separately per bucket. Sum the capacities to give `C`. Let `T = min(remaining_lots, C)` be the total scheduled quantity. When `C` is zero, the schedule is all zero.
4. When `C` is positive, apportion `T` in proportion to capacity. Start each bucket at `(T * capacity[i]) // C`. Assign any remaining whole contracts one per bucket in order of decreasing `(T * capacity[i]) % C`, breaking equal remainders by earlier bucket start. Stop when the schedule sums to `T`.
5. Return `complete` when `remaining_lots - T` is zero and `shortfall` when it is positive. An all-zero forecast or rate is usable and may produce `shortfall` with zero scheduled lots. A shortfall remains unscheduled at the end of the horizon.

[OWNER] Return a dictionary with exactly four keys. `status` is exactly one of `forecast_missing`, `forecast_stale`, `complete`, or `shortfall`. `capacity_lots` and `scheduled_lots` are lists of whole-contract integers with one entry per input bucket in order. `unscheduled_lots` is an integer. The output has no interval or distribution fields.

[OWNER] A usable forecast with `volume_lots = [19, 20, 41]`, `participation_bps = 1000` and `remaining_lots = 4` gives `capacity_lots = [1, 2, 4]`, `scheduled_lots = [1, 1, 2]`, `unscheduled_lots = 0` and `status = "complete"`.

## Invariants and budget

- [OWNER] `forecast_visibility` binds the plan to the highest visible publication and revision.
- [OWNER] `forecast_freshness` blocks planning from missing or expired evidence and admits the exact age limit.
- [OWNER] `bucket_capacity` rounds each cap down and preserves the parent shortfall when the allowed amount is insufficient.
- [OWNER] `proportional_allocation` preserves the schedulable total, allocating it by capacity with the stated remainder order.
- [OWNER] The answer budget is 8,192 tokens. The grader timeout is 300 seconds.
