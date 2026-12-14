# Q63 · Which move came first?

## Provenance

[OWNER] Local register entry for Q63 (cross-instrument, partial). E02
(evidence/flow_engine.py, feed/on_second) supplies the point-in-time tape
discipline. E03 (evidence/label_outcomes.py, thin/outcome) separates
later outcome labels from observations. E04 (evidence/aggregate.py,
split gate and analyse) supplies the research checks audited below.
E01 (evidence/FLOW42-MATRIX.md) is coverage context only. The paired
episodes, timing bounds, descriptive summary and audit encoding are new.

## Boundaries

[OWNER] This is synthetic replay and method review, with no capital
control or trade instructions. No marker data are used. The 55 discovery
and 74 holdout markers stay separate and untouched.
[EXCHANGE] No feed timing or clock guarantee is assumed.
[VENDOR] No commercial detector output or wire protocol is scored.
[EMPIRICAL] No measured ES/NQ lag or timing calibration is supplied.
[HYPOTHESIS] Either instrument might lead. Temporal order alone establishes
neither causation nor an edge. Episodes may overlap. Even unanimous
observations describe only this sample, with no independence, significance
or out-of-sample claim.

## Interface

[OWNER] Submit only one ```python fenced block defining analyze(data).
Use integer arithmetic only. Optional imports are collections, itertools,
functools, math and typing. No I/O, environment access or processes.
Each call is independent, including two calls with fresh copies of the
same input in one module. Return a plain dict with exactly three keys
pairs, summary, defects. Use plain JSON lists, strings and integers.

[OWNER] data has decision_time_ns (inclusive integer cutoff), events
(unordered list), and audit (metadata only). Each event is a dict with
integer session, episode, event_time_ns, recv_time_ns, error_ns and
symbol ("ES" or "NQ"). Each represents a preidentified move in a matched
episode on a common nanosecond clock. Session IDs are authoritative across
clock changes. Times and errors are nonnegative. Repeated records for
the same (session, episode, symbol) are identical. No corrections or
other event kinds occur.

[OWNER] Keep only records with BOTH timestamps at or before the cutoff.
Collapse duplicates. For each (session, episode) with any visible record,
ordered by numeric session then numeric episode ascending, append one
row to pairs. A missing side gives [session, episode, [], "missing"].
Never match across keys or infer an unseen key.

[OWNER] Each event time t has independent bounded error e, so the possible
time lies in [t-e,t+e] inclusive. For complete pairs compute d = NQ event
time minus ES event time and r = sum of errors. Emit
[session, episode, [d-r,d+r], label] in ns. Label "ES" if the lower
bound is strictly positive, "NQ" if the upper bound is strictly negative,
"simultaneous" for [0,0], otherwise "uncertain" (including touching zero).
Receipt time controls availability only.

[OWNER] summary describes all visible keys. In order of precedence use
"empty" for no rows, "incomplete" for any missing side, "unresolved"
for any uncertain interval, "mixed" for multiple distinct remaining
labels, otherwise the sole label ("ES", "NQ" or "simultaneous").

[OWNER] Independently audit a proposed follow-up outcome study of BOTH
directions. audit contains integer flags (1 yes, 0 no) causal (definitions
fixed before evaluation and only causal inputs), protected (validation
or holdout accessed), frozen (definitions frozen before such access),
block (bootstrap resamples sessions then events within selected sessions),
bh (Benjamini-Hochberg reported across both directions separately at
each stop), and loso (list of four signed integers, minimum leave-one-
session-out mean excess in thousandths of a tick, ES then NQ at stop 8,
then ES then NQ at stop 12, exact on these fixtures).

[OWNER] defects lists ALL applicable strings once in this order, even
for empty events. Include "causal" if causal=0, "freeze" if protected=1
and frozen=0, "loso" if any minimum is <=0, "block" if block=0, "bh"
if bh=0. Otherwise return [] for defects. Audit flags describe an
independent protocol report and never alter pairs or summary. This
checks selected E04 violations only. A clean list grants no F4 pass,
selection or permission to read protected data.
