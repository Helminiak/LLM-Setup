# Q06 — liquidity sweeps versus cancellations and ordinary execution

## Objective and artifact

[OWNER] Correct the existing q06 in place. Implement
`solve(events, snapshots, side, start_price_tick, decision_time_ns,
min_sweep_levels, min_sweep_qty, min_cancel_qty) -> dict`. Return the entire
answer as exactly one `python` fenced block, with no prose or other blocks.
Use Python standard library only. Permitted imports are `math`, `collections`,
`itertools`, `functools`, `bisect`, and `heapq`. Do not read files, network,
environment, or stdin, spawn processes, print, or exit. Inputs may be mutated;
results must not depend on earlier calls. All
numeric inputs and outputs are integers (never floats or booleans).

## Provenance

- [OWNER] E01 is reused from local `evidence/FLOW42-MATRIX.md`, especially
  “Support/Resistance & stop runs” and “Data we verified is available”. E02 is
  reused from `evidence/flow_engine.py`, defaults at line 33 and
  `_agg_complete` at lines 234–257. Copies of those existing artifacts were
  read locally; no new market investigation or holdout data was used.
- [OWNER] Reused E02 ingredients: at least three same-direction aggressor
  orders, at least 120 contracts, at least three ticks of directed net
  displacement, and a three-second temporal gate. E08/E09 are register
  context for execution grouping and detector interfaces, not new evidence.
- [VENDOR] E01 records TTW Sweeps/Native Stop Runs as DIRECT **display**
  coverage and says no programmatic output was found. That matrix entry is
  the behavioral-reference artifact; q06 does not reproduce TTW logic or
  claim equivalence or superiority.
- [OWNER] There is a real definition discrepancy: the register/matrix says
  “within 3 s”, but E02 tests each adjacent order's start against the previous
  order's end, retains 30 seconds, and has a cooldown. This task explicitly
  chooses a stricter **total** three-second window over all target prints
  in the current contiguous segment. It also adds full consumption of a
  contiguous level prefix and missing-ID abstention. It is not an exact
  port of E02; there is no adjacent-gap chaining, cooldown, or predictive
  score. Opposite-direction trades update depth but do not reset the target
  evidence segment. Integer IDs stand in for exporter aggressor groups.

## Boundaries

- [OWNER] Every JSON field, replay rule, threshold, output and precedence
  below is a supplied synthetic contract. These fields are not CME, Rithmic,
  Bookmap, NinjaTrader, Flow42 or TTW wire formats or lifecycle assertions.
- [EXCHANGE] Sequence-gap recovery motivates the discipline, as recorded in
  `BASELINE.md`; this task's sequence and snapshot schemas are owner-defined.
  No external exchange specification is required to solve the task.
- [VENDOR] Commercial detector behavior is reference context only, backed
  by the cited matrix; commercial output is never the oracle.
- [EMPIRICAL] The register's E08 capture coverage does not establish that
  all trades carry order IDs. These fixtures are entirely synthetic, and
  no corpus frequency, marker or held-out observation is scored or encoded.
- [HYPOTHESIS] Predictive value of sweeps and the attribution of a burst to
  true stop orders are unvalidated here. MBO provides no order-type flag
  in the cited evidence. True stop identity, queue priority, profitability,
  vendor detector equivalence, and optimal thresholds are outside the API.
- [OWNER] This is a non-capital-critical evidence classifier; it cannot send
  orders, maintain positions, or change risk limits. A5 position-accounting
  coverage is inapplicable. Mutants here are author-written and mechanical
  validation does not replace the independent A7 challenge for acceptance.

## Input domain

[OWNER] The eight argument names and order above are unchanged. `side` is
`A` (asks, target direction `buy`, positive price direction) or `B` (bids,
target direction `sell`, negative price direction). `start_price_tick` is
an integer tick relative to an arbitrary reference, possibly negative.
`decision_time_ns` is a nonnegative integer. The three `min_*` arguments are
positive integers. Prices, contracts, sequence numbers and timestamps are
exact integers of arbitrary Python precision; no currency arithmetic exists.

[OWNER] `events` is a list of objects with these mandatory keys:

| Key | Domain / meaning |
|---|---|
| `seq` | positive integer; first visible sequence can be any value |
| `event_time_ns` | nonnegative integer, descriptive event time |
| `recv_time_ns` | nonnegative integer, receive time |
| `decision_time_ns` | nonnegative integer, availability to this classifier |
| `session_id` | arbitrary nonempty string, passed through in `sessions` |
| `kind` | exactly `quote`, `trade`, or `cancel` |
| `side` | exactly `A` or `B` |
| `price_tick` | integer |
| `qty` | nonnegative integer for quote; positive integer otherwise |

[OWNER] A trade additionally has `aggressor` exactly `buy`, `sell`, or
`unknown`, and `aggressor_order_id` either a positive integer or null.
The same known ID on multiple prints means one aggressor order. IDs are
consistent within a session, and are keyed by `(session_id, ID)` across
sessions. A print can consume an entire level or only part. No execution
start/end flag or stop-order flag is inferred. Quote sets absolute displayed
quantity, cancel removes quantity, and trade consumes quantity, regardless
of whether its direction is known. Missing book levels have quantity zero.

[OWNER] `snapshots` is a list with unique `snapshot_seq` values. Each snapshot
has integer `snapshot_seq`, `recv_time_ns`, `decision_time_ns`, nonempty string
`session_id`, and `levels`, a list of `{side, price_tick, qty}` objects with
unique `(side, price_tick)` pairs, valid sides, integer ticks and nonnegative
integer quantities. All inputs obey these structural domains; malformed
types, missing mandatory keys, unknown event kinds and conflicting snapshots
are outside the scored domain. Overconsumption is inside the scored domain.
Timestamps need not be monotone in sequence order. No clock or DST conversion
is requested; explicit session IDs are authoritative.

## Replay and error precedence

[OWNER] First retain events satisfying **both** `recv_time_ns <=` the call
horizon and event `decision_time_ns <=` the call horizon. Event time never
admits an otherwise unavailable event. If none remain, return exactly
`{"status":"abstain","reason":"no_data"}`.

[OWNER] Before replay, deduplicate by `seq` over the whole visible stream.
Every extra exactly equal object adds one to `duplicate_count`. Any unequal
same-sequence objects return exactly
`{"status":"abstain","reason":"conflicting_duplicate"}`. This error wins
over all replay errors. Sort unique visible events by sequence, not input
order, event time or receive time. The first event starts from an empty book.

[OWNER] Between events, if the next sequence is not previous + 1, use only
a snapshot with `snapshot_seq == next_seq - 1` whose receive and decision
times are both <= the horizon. If absent, return exactly
`{"status":"abstain","reason":"unrecovered_gap"}`. Replace the **entire**
book from the snapshot, retain the historical sessions and duplicate count,
add the snapshot's session, and reset all classification evidence: trades,
cancels, consumed levels and unknown-identity flags. A snapshot restores
depth but cannot reveal executions in the gap. Classify only the final
contiguous recovered segment. Any earlier replay error is terminal and
cannot be repaired by a later snapshot.

[OWNER] For a trade or cancel greater than current displayed quantity,
return exactly `{"status":"abstain","reason":"invalid_transition"}`.
Gap handling precedes applying that event, so unrecovered gap wins over
overconsumption on the same event. All other events update depth normally.
There is no age filter on visible events and no execution report is dropped
merely because its event timestamp is old.

## Evidence metrics and classification

[OWNER] The following metrics use only the final contiguous segment:

- `target_trade_qty`: sum quantities of target-side trades whose aggressor
  equals the target direction. Opposite-side trades update their own book
  only. Known opposite-direction trades on the target side update depth
  without contributing to the sum.
- `cancel_qty`: sum quantities of explicit target-side cancels. Quote
  reductions and zero quotes are neither executions nor explicit cancels.
- Consumed levels: unique target-side prices at which a target-direction
  trade leaves exactly zero displayed quantity. Partial trades count toward
  volume and duration but do not independently mark consumption. Once
  consumed, a price remains in this evidence set even if replenished later.
- `sweep_levels`: the **entire** consecutive prefix of consumed ticks from
  `start_price_tick`, stepping +1 for A or -1 for B, returned in ascending
  numeric order. It is not truncated at `min_sweep_levels`. `levels_consumed`
  counts all unique consumed levels, including those outside that prefix.
- `remaining_qty_at_start`: current target-side displayed quantity at the
  supplied start tick, or zero if absent.

[OWNER] Evidence is uncertain if **any** target-side trade in the final
segment has `aggressor=unknown` or null aggressor ID, including trades before
the first known trade. Known trade metrics still appear in the output.

[OWNER] A qualifying sweep requires all of the following, inclusively:
no uncertainty; prefix length >= `min_sweep_levels`; at least **three
distinct `(session_id, aggressor_order_id)` pairs** among target-direction
trades; `target_trade_qty >= max(120, min_sweep_qty)`; directed displacement
from the first to the last target-direction trade in sequence order >=
**three ticks**; and `max(event_time_ns)-min(event_time_ns) <= 3000000000`
over **all** target-direction trades in the final segment, including partial
fills and prints outside the prefix. No target trades means zero duration
and displacement and cannot qualify. Gates are owner requirements, not
universal market definitions.

[OWNER] After a valid replay choose exactly the first matching row:

| Condition | `label` | `reason` |
|---|---|---|
| uncertainty | `abstain` | `insufficient_aggressor_evidence` |
| sweep and `cancel_qty >= min_cancel_qty` | `abstain` | `mixed_sweep_and_cancellation` |
| sweep | `sweep` | `consecutive_levels_consumed` |
| `cancel_qty >= min_cancel_qty` and `target_trade_qty == 0` | `cancellation` | `explicit_cancellation` |
| `target_trade_qty > 0` and `cancel_qty == 0` | `ordinary_execution` | `single_level_execution` |
| otherwise | `abstain` | `insufficient_evidence` |

[OWNER] `single_level_execution` is preserved legacy vocabulary: it covers
all ordinary execution, including slow multi-level bursts. Subthreshold
cancellation does not hide a qualifying sweep; subthreshold cancellation
mixed with nonqualifying execution yields insufficient evidence.

## Output schema and complete string vocabulary

[OWNER] Errors return exactly the two keys specified above. A successfully
replayed stream returns exactly these eleven keys:
`status`, `reason`, `duplicate_count`, `last_seq`, `sessions`, `label`,
`target_trade_qty`, `cancel_qty`, `levels_consumed`, `sweep_levels`,
`remaining_qty_at_start`. The six count/sequence/quantity values are integers;
`sweep_levels` is an ascending integer list, empty when the start tick was
not consumed. `sessions` is a sorted, unique string list containing every
visible event session plus every applied snapshot session, including
pre-recovery history. These strings are copied from arbitrary input IDs.
There are no interval or distribution outputs.

[OWNER] `status` vocabulary is exactly `complete`, `recovered`, `abstain`.
Successful replay is `recovered` if at least one snapshot was applied,
otherwise `complete`, even when classification label is `abstain`.
Only replay errors use status `abstain`. `label` vocabulary is exactly
`sweep`, `cancellation`, `ordinary_execution`, `abstain`. `reason` vocabulary
is exactly `no_data`, `conflicting_duplicate`, `unrecovered_gap`,
`invalid_transition`, `insufficient_aggressor_evidence`,
`mixed_sweep_and_cancellation`, `consecutive_levels_consumed`,
`explicit_cancellation`, `single_level_execution`, `insufficient_evidence`.
Error precedence and successful reason precedence are specified above.

## Declared invariants, coverage and budgets

[OWNER] `execution_attribution`: book reductions are classified only with
their stated execution/cancel evidence; prints sharing an ID are one order.
`bounded_sweep`: all count, quantity, level, displacement and duration gates
bind. `causal_visibility`: both availability clocks bind, including snapshots.
`replay_integrity`: sequence sorting, exact deduplication, book arithmetic,
recovery replacement and segment reset bind. `evidence_sufficiency`:
uncertain or mixed evidence requires the specified abstention precedence.
Cases tag these invariants with positive, negative, boundary and interaction
coverage; mutant headers name targeted violations. Mutants are standalone
implementations, not imports of the reference.

[OWNER] The grader builds a literal case plan in the parent, calls the
candidate twice for each case in one persistent subprocess, snapshots each
result, and compares **both**, including the second result. A candidate exit,
missing result, exception, timeout or malformed completion cannot pass.
The grader uses subprocess resource limits and Python audit restrictions;
this is not a claim of qualified hostile-code OS isolation. Budgets:
8192 answer tokens, 300 seconds check timeout, 12 seconds candidate wall
time, 5 seconds candidate CPU, 256 MiB address space. Grader runtime on
the reference must be under 60 seconds. Mechanical validation is separate
from independent acceptance.
