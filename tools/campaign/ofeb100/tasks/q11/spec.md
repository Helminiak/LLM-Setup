# Q11 · Causal 20-session minute-of-day volume baseline

## Provenance

[OWNER] OFEB-100 card t_85792f6a. EVIDENCE-REGISTER Q11 sets the five-session
adaptive floor. E03 (label_outcomes.py, main, grid baseline) supplies the
direction matching within session. E04 (aggregate.py, analyse) supplies session
blocks, leave-one-session-out sensitivity and the bootstrap ranks. Here each
block contains one minute total, so within-block resampling is degenerate.
E02 (flow_engine.py, on_trade and Rolling) provides context for signed flow
and trailing history. E01 (FLOW42-MATRIX.md, VolDynamics and Adaptive scaling)
is a behavioural reference only for the multi-day volume problem.

[OWNER] The 20-session window comes from the assignment. This exercise adds
synthetic versioned minute totals and an exact integer summary. All interface
rules below are owner-defined and fixed before evaluation.

## Submission

[OWNER] Return exactly one fenced ```python block with a Python module defining
baseline(data). No prose or other fences. Only random and collections may be
imported. No files, environment access, processes, network or I/O. Use only
integer arithmetic. Return a fresh deterministic result on every call. The
same module receives two fresh copies per case and both returns are graded.
This is a non-capital-critical statistics task with an 8192-token budget and
300 s outer grader limit (12 s worker wall time for the suite).

## Input and selection

[OWNER] data is a dict with integer session, minute, direction, decision_time_ns
and a list rows. Each row is a dict of integers session, minute, direction,
revision, volume, event_time_ns and recv_time_ns. Inputs are valid. Sessions
are consecutive positive trading-session ordinals including sessions without
data. The query session is in progress. Minute is an authoritative local
wall-clock bucket 0..1439 already mapped across offset changes. Repeated local
minutes are combined upstream. Never derive buckets from timestamps. Query
direction is 1 (buy) or -1 (sell). Row direction 0 means unknown and never
matches. Timestamps are nonnegative nanoseconds on a common synthetic clock.
Event time marks publication at source, receipt time local availability.
Clock skew is possible. Rows may arrive in any order.

[OWNER] Select only sessions S-20 through S-1 inclusive for query session S,
with exactly the query minute and direction. Never extend the window for gaps.
Both timestamps must be <= decision_time_ns before resolving revisions.
For each matching session take the largest visible nonnegative revision.
Duplicate copies agree in volume. Each revision replaces the entire bucket.
Volume is contracts, zero included. A winning -1 withdraws that observation
without fallback. A higher revision may restore it. Missing buckets contribute
nothing. Count each surviving session once.

## Output

[OWNER] Return exactly a dict with keys sessions, mean, loso_min, ci95.
All values are lists of plain integers. sessions contains contributing ordinals
in increasing order even on abstention. For fewer than five contributors,
return [] for each other field. This takes precedence over all calculations.
Otherwise, let x be the corresponding volumes in that order, n their count,
and T their sum. Return unreduced [numerator, denominator] pairs for mean
[T,n] and loso_min, the smallest mean after removing any one session
[T-max(x),n-1]. Do not reapply the floor to these deletions.

[OWNER] ci95 is [lower_sum,upper_sum] with common implicit denominator n.
Initialize Python random.Random(5) anew per query. For each of 2000 replicates
sum n draws x[rng.randrange(n)] with replacement from the same generator.
Sort these sums ascending and return elements at zero-based indices 50 and
1949. No interpolation, division or rounding. There are no string-valued
outputs. For five volumes all equal to 3 the three summaries are [15,5],
[12,4] and [15,15].

## Boundaries

[OWNER] Synthetic development snapshots only. Overlapping rolling windows
share sessions and cannot count as independent trials. The interval describes
sampling variation under session resampling. Five observations permit a
summary, with no guarantee of precision. This is a feature computation.
No stops, hypothesis tests or F4 selection occur. Downstream F4 still requires
LOSO minima at every stop, session-block inference, Benjamini–Hochberg and
frozen definitions before validation or holdout access. No E07 markers used.
Raw trade reconstruction, sequence recovery and timezone conversion are upstream.

[EXCHANGE] No exchange protocol or calendar is asserted.
[VENDOR] No commercial detector formula or equivalence is assumed.
[EMPIRICAL] No measured market performance or out-of-sample claim is made.
[HYPOTHESIS] Predictive value of unusual volume remains untested and ungraded.
