# Q61 · How far did the market move around our executions?

## Provenance

[OWNER] Q61 local register entry. Reuse E02 (evidence/flow_engine.py lines 202–210) grouping component prints before measurement and E03 (evidence/label_outcomes.py lines 108 and 179) direction-matched session baselines. E04 (evidence/aggregate.py lines 12–17 and 32–50) informs the research audit.

[EMPIRICAL] E08 as recorded in E01 (evidence/FLOW42-MATRIX.md line 25) reports 391,764 aggressor groups from execution boundaries in one 5.9-hour capture. These groups alone cannot identify our fills. [VENDOR] E10 lifecycle evidence is context only. [OWNER] This adds synthetic ownership, parent joins, overlap exclusion and exact single-horizon excess movement. No real reports or marker data are used.

## Boundaries

[EXCHANGE] No contract conversions are scored. [VENDOR] No commercial formula, wire mapping or timing guarantee is assumed. [EMPIRICAL] Fixtures establish no population effect. [HYPOTHESIS] Our orders caused the excess movement. Selection and common news remain possible even with matched controls.

[OWNER] This descriptive audit authorizes no orders, capital decisions, strategy selection or out-of-sample claims. The checklist detects missing research safeguards from attestations only. It cannot certify validity. No validation or holdout data may be loaded.

## Candidate contract

[OWNER] Everything below defines the synthetic interface. Return only one ```python fenced block defining estimate(data) in Python 3. Use integers throughout, native lists and dictionaries, no floats, booleans, I/O, environment access, processes or network. Optional imports are collections, itertools, math, fractions, bisect and functools. Each call is independent and repeated in the same process.

Input is a dict with decision_time_ns D, horizon_ns H (>0), max_age_ns A (>=0), fills, quotes, controls and audit. All scalar inputs are integers. Event lists are unordered. Times are absolute nanoseconds. Prices are ticks from a common arbitrary origin. Session IDs partition all joins. Each fill and quote has session, event_time_ns t and recv_time_ns r with t <= r. Use only rows received by D inclusive.

* Each fill also has parent, execution, own (1 ours, 0 external), side (+1 buy, -1 sell, 0 unknown), qty (>0 contracts) and price. Ignore external fills. Collapse exact replays by (session, execution). IDs may recur across sessions. Reports are final with no conflicting copies, busts or revisions. Never age out a fill. Group by (session, parent). Within each group sum qty to Q and use earliest t as start S and latest t plus H as end E. Measure the observed portion even for partial orders. Fill price is irrelevant to midpoint movement.
* Each quote is a full snapshot with bid < ask, unique t per session. For the pre mark choose the greatest t strictly below S with r <= S. For the post mark choose the greatest t <= E with r <= E. Require post t strictly after the last fill time. Require mark time minus t <= A at each mark (mark times S and E respectively). Use bid + ask as twice the midpoint in ticks.
* Controls are frozen historical summaries [session, side, drift2], unique per session and known side, available before all fills. drift2 is already direction-signed baseline movement in half-ticks. Never sign it again or borrow across sessions.

Produce one row [session,parent,Q,reason,x] per observed own group sorted by session then parent ascending. First matching reason wins.
1. "SIDE" if any side is unknown or sides disagree.
2. "PENDING" if E > D.
3. "OVERLAP" if another observed own group in this session has a closed interval [S,E] intersecting this one, including a shared endpoint. Include even groups rejected for other reasons in this check.
4. "PRE" then "POST" for a missing or inadmissible respective mark.
5. "CONTROL" if the matched baseline is missing.
6. "USED" otherwise. Only here x = side * (post doubled midpoint - pre doubled midpoint) - drift2. Else x = 0.

Return exactly {"rows": rows, "impact": impact, "uncertainty": uncertainty, "missing": missing}. Across USED rows only, impact is the unreduced pair [sum(Q*x), sum(Q)] representing half-ticks per contract. Use [] for no estimate, including empty input. uncertainty is "NO_SAMPLE" when empty and "DESCRIPTIVE_ONLY" otherwise, even at zero movement. Never infer causation.

Separately audit a proposed downstream multi-strategy validation study. audit is six 0/1 attestations in this order. Return in missing the following strings for every zero, in order, or [] if all supplied. This never changes the descriptive rows.
* "CAUSAL" for absent prior-only definitions fixed before evaluation.
* "FREEZE" for absent freeze before validation or holdout access.
* "LOSO" for missing positive leave-one-session-out minimum at every stop.
* "BLOCK" for absent session-block bootstrap confidence intervals.
* "BH" for absent Benjamini-Hochberg correction across tests.
* "FORWARD" for absent walk-forward separation.
