# Q73 · How uncertain is mean excess when outcomes cluster by session?

## Provenance

[OWNER] No evidence-register Q-row exists for Q73: the register's assignment
table (EVIDENCE-REGISTER.md section 2) has rows for Q01–Q20 only, and no row is
invented for Q73; reuse and gap are stated inline here. E03
(`label_outcomes.py`, outcome, thin and main) supplies the upstream contract
for next-second entry, conservative stop-first labels, thinning and
direction-matched session baselines; its recorded nanosecond thinning unit
mismatch is noted, and because it works in float ticks (`TICK = 0.25`,
`SLIP = 0.5`, `COST = 1.0`) with no integer-cent accounting, the exact
integer/fixed-point handling here is `[OWNER]`, never an E03 capability. E04
(`aggregate.py`, analyse and split gate) supplies the two-level bootstrap,
stop-wise diagnostics and screen. The executable computes BH within each stop
despite its broader header wording. Follow the executable. E01
(`FLOW42-MATRIX.md`) and E02 (`flow_engine.py`, Rolling) provide context for
point-in-time signals only. No detector output serves as an oracle. The gap is
that no existing artifact specifies session-clustered confidence intervals
over synthetic as-of batches; this assignment adds those batches, exact
fixed-point rounding and paired clustering tests.

## Boundaries

[OWNER] This is a statistical report without order authority, classified
non-risk-critical. Budget 8192 tokens, grader timeout 300 seconds. All contract
rules below are owner-defined. [EXCHANGE] No exchange semantics required.
[VENDOR] No commercial equivalence asserted. [EMPIRICAL] No measured market
results, licensed data, pilot session or discovery/holdout markers used.
[HYPOTHESIS] Within-session dependence is plausible even after thinning because
900-second outcome windows can overlap. The session model does not establish
independence across days, exact coverage, predictive value or profitability.
No walk-forward claim, selection of a shortlist or holdout evaluation is scored.

## Candidate contract [OWNER]

Return only one ```python fenced block defining estimate(x) in Python 3.
Use integer arithmetic only, including exact ratios via integer operations.
Allowed imports are random, collections, itertools, math, functools, bisect and
typing. No I/O, environment access, processes or persistent state between calls.
Both calls on fresh copies in one process must agree with the specified result.

Estimate nominal 95% intervals for event-weighted mean excess. Treat sessions
as the outer sampling units. An independent draw from all pooled events loses
session clustering. A session-only draw misses the required inner resampling.

Input x is a dict with split ("dev" or "val"), frozen (0 or 1), decision_time_ns
and sessions. Definitions are causal and predeclared. For val, frozen certifies
the retained definitions were frozen before access. If val and frozen is 0,
return {"status":"locked","rows":[]} before inspecting sessions. Otherwise
keep only batches received by decision_time_ns inclusive. If none remain,
return {"status":"empty","rows":[]}. Otherwise return {"status":"ok","rows":R}.
These are the only statuses, in that precedence.

Sessions is an ordered list (key "sessions") of unique complete session dicts.
Each contains event_time_ns (batch completion), recv_time_ns (availability,
at or after completion) and data. Times are integer ns on one clock. Only
receipt governs visibility. Preserve input order. Each data list has the same
one or more hypotheses in fixed order. Each hypothesis is a two-element list
in stop order 8 then 12 ticks. Each element is [base, nets], with base the
same-session, same-direction baseline and nets a nonempty ordered list of
already thinned event net outcomes for that direction. Both use signed integer
hundredths of a tick, already net of costs. Subtract base once from each net.
No missing or invalid fields. Sizes can differ between sessions.

R is a list in hypothesis order. Each row has exactly keys stops (two result
dicts in stop order), screen (1 if both passed else 0), worst (smaller of the
two lower CI endpoints). Each stop result has exactly the following keys.
Round all requested numbers to nearest integer with exact ties to even.
Flags are integers, never booleans.

- mean is the pooled event mean excess in thousandths of a tick (multiply
  the mean in input units by 10 before rounding).
- loso is the minimum remaining pooled event mean after dropping each whole
  session in turn, rounded in input units. Use [] for just one session.
- pct is the rounded integer percentage of sessions with strictly positive
  sum among sessions having at least three events. Use -1 if none qualify.
- ci is [lower, upper] in input units. Start a fresh Python random.Random(5)
  per stop per call. Continue its stream across hypotheses in input order,
  even for insufficient samples. For each of 2000 replicates first use
  rng.choice on the ordered session list S times with replacement, S being
  the number visible. Then for each selected occurrence in draw order use
  rng.choice on that session's excess list once per original event there,
  with replacement and fresh draws even for repeated sessions. Pool all drawn
  events and divide their sum by their actual count. Sort the 2000 means
  ascending and report rounded elements at zero-based indices 50 and 1949.
- raw is the E04 two-sided tail statistic in ten-thousandths. Count unrounded
  replicate means <= 0 and >= 0 separately, including ties in both. Return
  max(5, 10 times the smaller count). Even 20000 is possible for all zeros.
- bh is Benjamini–Hochberg adjusted raw in the same units. Within each stop
  sort all m hypotheses by raw ascending. For each one-based rank i report
  the rounded minimum of 10000 and all raw[j] * m / j for ranks j >= i.
  Map back to input order. Neither BH nor CI gates the screen.
- passed is 1 exactly when there are at least 30 events and 6 sessions,
  reported pct >= 70, reported mean > 0 and reported loso exists and > 0.
  Otherwise 0. Always report all diagnostics even when passed is 0.
