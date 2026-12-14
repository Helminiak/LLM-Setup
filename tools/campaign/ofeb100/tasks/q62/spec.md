# Q62 — Transient versus permanent impact separation

[HYPOTHESIS] An executed order's observed price displacement is made of two parts: a transient spike that decays back by a horizon after the event, and a permanent shift that persists. A desk records a ledger of displacement components and classifies each as one of the two. Separate them so the two parts add exactly to the observed displacement, with no double counting, and reject any classification that claims a component as both.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `separate(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `separate` twice on fresh copies of each input in one process and compares both calls.

[OWNER] Input is a dict with the following keys. All numbers are integers. Lists may be unordered.

- `leg` is `"outright"` or `"calendar_spread"`; any other value is unknown.
- `horizon_s` is the positive number of seconds after the event at which a transient impact has fully decayed. A transient classification is admissible only strictly before `horizon_s`; at or after `horizon_s` the displacement can only be permanent.
- `pre_tick` is the reference price in integer ticks immediately before the impact began. It may be any integer.
- `marks` is a non-empty list of `[t, tick]`: an observed price, in integer ticks, at integer time `t` seconds after the event, with `t >= 0`. All mark times are distinct. The mark with the largest `t` is the settled observation. Each mark is an observation, not a classification; it carries no label.
- `segments` is a list of `[seg_id, t, delta_ticks, labels]` describing one recorded displacement component: `seg_id` is a positive unique integer, `t >= 0` is the integer time at which the component is recorded, `delta_ticks` is a signed integer displacement in ticks attributed to the component, and `labels` is a list of class names drawn from `"transient"` and `"permanent"`. `labels` may be empty and may repeat the same class.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. Convert a tick displacement to cents with `tick_cents` for `leg`: outright 1250, calendar_spread 250.

[OWNER] The observed displacement in ticks is defined from the marks: `observed = tick of the mark whose t is greatest, minus pre_tick`. It is computed from the settled observation, never from the order in which the list happens to be given.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "permanent_ticks": int, "transient_ticks": int, "residual_ticks": int, "permanent_cents": int, "transient_cents": int, "total_cents": int, "assigned": list}`. For each early return, every integer field is 0 and `assigned` is empty.

1. If `horizon_s <= 0`, or `marks` is empty, or any mark has `t < 0`, or two marks share the same `t`, or any segment has `t < 0`, has `seg_id <= 0`, or repeats a `seg_id`, return status `"invalid"`.
2. If `leg` is neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"`.
3. If any segment's `labels` contains both `"transient"` and `"permanent"`, return status `"overlap"`. A single component claimed by both classes is not a decomposition; it is rejected rather than split.
4. If any label in any segment's `labels` is neither `"transient"` nor `"permanent"`, return status `"unknown_class"`.
5. If any segment has an empty `labels` list, return status `"unclassified"`.
6. If any segment whose `labels` contains `"transient"` has `t >= horizon_s`, return status `"label_time_conflict"`. A transient label at `t == horizon_s - 1` is admissible; at `t == horizon_s` it is not. A `"permanent"` label is admissible at any `t >= 0`, including at and after `horizon_s`.
7. If the sum of `delta_ticks` over all segments does not equal `observed`, return status `"imbalance"`.
8. Otherwise status is `"ok"`, and the decomposition is reported:
   - A segment resolves to one class: `"transient"` if its `labels` contains `"transient"`, otherwise `"permanent"`. A repeated identical class in `labels` is one class counted once; it is neither an overlap nor a second contribution.
   - `assigned` is `[[seg_id, class], ...]`: one entry for every input segment, ascending by `seg_id`. No segment is dropped and none appears twice.
   - `permanent_ticks` is the sum of `delta_ticks` over segments resolved to `"permanent"`, each such segment counted exactly once; `transient_ticks` is the same sum over segments resolved to `"transient"`.
   - `residual_ticks` is `observed - permanent_ticks - transient_ticks`.
   - `permanent_cents = permanent_ticks * tick_cents`; `transient_cents = transient_ticks * tick_cents`; `total_cents = observed * tick_cents`.

[OWNER] `status` takes only `"invalid"`, `"unknown_leg"`, `"overlap"`, `"unknown_class"`, `"unclassified"`, `"label_time_conflict"`, `"imbalance"`, `"ok"`, with the precedence of the numbered rules above. On `"ok"`: `residual_ticks` is 0, `permanent_ticks + transient_ticks` equals `observed`, and `permanent_cents + transient_cents` equals `total_cents` equals `observed * tick_cents`. Transient plus permanent therefore equals the observed displacement exactly, with no component counted in both classes. The result is independent of the order of `marks` and `segments` in the input.

## Provenance

[OWNER] Q62 builds on the existing register without inventing a vendor decomposition. Reused directly: E02 `flow_engine.py` — every observation is stamped on the causal clock that produced it and is evaluated point-in-time, so the settled observation is selected by its time and the ledger is read independent of list order. E03 `label_outcomes.py` — the cost and tick accounting discipline (integer ticks and cents, a round-trip cost charged once rather than twice), reused here as the rule that each component is charged to exactly one class once. E04 `aggregate.py` — causal definitions are fixed before evaluation and the reporting block is the unit of accounting, reused as the rule that the decomposition must reconcile to the observed displacement from definitions stated in advance. No contribution is drawn from E01/E05 Flow.42 or E06 Flow.42 REA: those dossiers describe absorption, auction and structure components, not an impact-decay decomposition, and no such component is asserted here. The market-impact register rows for Q61 and Q62 carry no verified commercial impact model in E01–E10; the gap is recorded rather than filled with a vendor claim.

[OWNER] Added here, and owned by this task rather than presented as market behaviour: the synthetic ledger-of-segments contract, the settled-mark definition of observed displacement, the closed status vocabulary with explicit precedence, the rule that a segment claimed by both classes is rejected, the horizon admissibility rule for transient labels (strictly before `horizon_s`), the exact-conservation arithmetic (`residual_ticks == 0` and permanent plus transient equals observed), and the duplicate-identical-label rule that the same class is counted once. The exercise does not fit a decay curve, estimate a decay constant, measure an impact coefficient, or reproduce any vendor's impact model.

## Boundaries

[OWNER] All packets, marks, segments, times, horizons and displacements are synthetic. No real licensed market data, execution record, marker corpus, discovery or holdout records are used. This task controls no orders or capital.
[EXCHANGE] ES point value, outright minimum tick and calendar-spread minimum tick follow the CME ES contract specification recorded in BASELINE.md; the tick-to-cent factors 1250 and 250 are derived from that table. No exchange rule about the size of market impact, its decay, or when it becomes permanent is asserted.
[VENDOR] No commercial impact model, Flow.42 component, TTW detector or Bookmap behaviour is asserted or approximated; the register records that no verified vendor impact decomposition exists in our evidence. No equivalence or superiority claim is made.
[EMPIRICAL] No measured impact-decay distribution, transient half-life, permanent-impact fraction or horizon is supplied; `horizon_s` is a per-packet input, not a calibrated constant.
[HYPOTHESIS] That an observed displacement decomposes additively into a decaying transient part and a permanent part, that every component is classifiable into exactly one of the two, and that transient impact is fully decayed at `horizon_s` are unvalidated premises of this synthetic exercise; the task grades only faithful accounting and rejection of a classification that claims a component twice.
