# Q17 · Can the published backtest shortlist be reproduced?

[OWNER] Return exactly one ```python fenced block containing a Python module defining
`audit(data)`. No other text, external I/O, environment access, processes or network.
Optional imports are fractions, math, itertools and collections. Use integer or exact
rational arithmetic throughout. Return ordinary JSON dictionaries and lists with
integer leaves (no booleans). Calls repeat in one module with fresh inputs. Both
results must be correct. This is a non-capital-critical validation task worth one
point. Budget 8192 tokens, 300 s grader timeout, 6 CPU seconds for all calls.

## Provenance

[OWNER] EVIDENCE-REGISTER Q17. Reuse E03 (label_outcomes.py, thin and outcome)
for greedy spacing and the horizon, and E04 (aggregate.py, analyse and final)
for the freeze requirement, screen, bootstrap summaries, adjustment and retention.
E04's header describes a joint testing family but its executable analyse computes
BH separately per stop. Use the executable grouping here. E01 FLOW42-MATRIX.md
and E02 flow_engine.py (feed, on_second, emit) provide point-in-time context only.
The evidence ledger, clock comparisons, overlap disclosure and publication audit
below are synthetic additions.

[ESTABLISHED] A feature received after a decision cannot justify it. Overlapping
label windows can induce dependence. Selecting winners before adjusting for all
tests can understate uncertainty.

## Audit contract

[OWNER] Input is one dictionary. All times are integer nanoseconds on a common
clock. All fields below are present. Return exactly the seven diagnostics below
plus clean. Always compute all diagnostics, including after a violation.

[OWNER] 1. last_edit is the final change to the definitions or retained set,
freeze is its recorded lock time and first_access is the earliest validation or
holdout read. Return freeze_error = 0 iff last_edit <= freeze < first_access,
else 1. These are metadata only. No validation observations are provided.

[OWNER] 2. trace is an unordered list of proposed development signals, each
with positive integer hypothesis h and session IDs (keys h and session),
event_time_ns of the latest feature event, recv_time_ns of its arrival
(event_time_ns <= recv_time_ns), and decision_time_ns of the signal.
Return late = number with recv_time_ns strictly after decision_time_ns.
For each (h, session) sort all decisions by decision_time_ns including late
rows and duplicates. Return thinned = total rows discarded by keeping the
first and then only decisions at least 120 seconds after the last kept one.
Return overlap = total rows whose nominal 900-second label window intersects
any earlier row's window in that sorted group before thinning. Each starts
one second after decision and excludes its right endpoint. Count a row once,
including equal-time repeats after the first. Empty trace yields three zeros.
Overlap alone is a disclosure, since thinning does not guarantee disjoint labels.

[OWNER] 3. tests is a separate development ledger, independent of the trace
sample. It has at most 100 unique (h, stop) rows with stop 8 or 12 and
positive integer h. Sessions exclude the pilot and already use thinned events.
Each row has sessions, a nonempty list of [event count, sum of excess in ticks]
pairs, one per represented session, counts positive. Excess is event net minus
its own session's direction-matched baseline net. Costs are already included.
Each row also supplies a trusted session-block bootstrap receipt from 2000
replicates resampling sessions with replacement and then, for each selected
session, its original number of events with replacement. ci is the ordered
95% [lower, upper] in hundredths of a tick at zero-based sorted mean indices
50 and 1949. tails is [number of means <= 0, number >= 0], zeros in both.

[OWNER] Return bh as [h, stop, adjusted] triples sorted ascending by h then stop.
Within each stop include every row, even incomplete and failed hypotheses.
Sort by raw p = max(1, 2 * min(tails)) / 2000 ascending. At one-based rank i
among m rows use min(1, min(raw_p[j] * m / j over j >= i)). Multiply by
10000 and round once to nearest integer, ties to even. Equal p gets equal
adjustment. This is reported only, never a gate.

[OWNER] 4. Return retained as an ordered list of h. Require BOTH stops and
the following at EACH stop. Round each stated statistic before comparison,
nearest with ties to even, using exact ratios to avoid binary artifacts.
Require at least 30 events and 6 represented sessions. Pooled mean (total
excess / total events) rounded to thousandths of a tick must be positive.
Omit each represented session in turn and recompute the event-weighted pooled
mean over the rest. The minimum rounded to hundredths must be positive.
Fewer than two sessions fails without computing that minimum. Among sessions
with at least 3 events require a nonempty set and fraction with strictly
positive excess rounded to hundredths at least 70/100. Rank passing hypotheses
by descending lesser of their two ci lower endpoints, ties by ascending h.
Take at most five. Empty tests yield empty bh and retained.

[OWNER] 5. claimed is the published ordered list of hypothesis IDs. Return
selection_error = 1 if claimed differs from retained in membership, multiplicity
or order, else 0. Return clean = 1 iff freeze_error, late, thinned and
selection_error are all zero, else 0. An honestly empty shortlist can be clean.

## Boundaries

[OWNER] The scored result audits supplied development records. Missing stops
prevent selection. It cannot certify unlogged access, reconstruct individual
outcomes or verify resampling from aggregates. Session IDs are authoritative.
There is no market feed recovery, trade execution or calendar conversion.
[VENDOR] No vendor semantics are assumed. [EXCHANGE] No exchange rule is graded.
[EMPIRICAL] No real marker data or measured returns are used.
[HYPOTHESIS] Predictive value and future profitability remain untested.
