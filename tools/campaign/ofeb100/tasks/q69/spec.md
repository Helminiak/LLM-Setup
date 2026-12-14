# Q69 — Which instruments belonged in the backtest?

## Provenance

[OWNER] No evidence-register Q-row exists for Q69: the register's assignment table (EVIDENCE-REGISTER.md section 2) has rows for Q01–Q20 only, and no row is invented for Q69; reuse and gap are stated inline here. E02 (`flow_engine.py`, prior and on_hi) supplies the point-in-time design precedent; no engine field or capture is asserted. E03 (`label_outcomes.py`, thin and the direction-matched session baseline) is a downstream reference only and is not cited for integer-cent arithmetic or calendar-spread handling, which it does not implement (float ticks `TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`). Reuse E04 (`aggregate.py`, predeclared F4 screen and split guard) directly as the requirement to freeze before validation access. None of these artifacts specifies historical instrument membership or survivor selection — that is the gap this synthetic universe audit adds upstream of labelling.

[OWNER] E04 still requires the leave-one-session-out minimum at every stop, session-block bootstrap intervals and Benjamini–Hochberg reporting. This audit neither performs nor replaces that screen. E01 (FLOW42-MATRIX.md) provides context only. No commercial behaviour is scored.

## Boundaries

[OWNER] Research integrity only, non-capital-critical. Synthetic data only. No E07 discovery or holdout markers. No [EXCHANGE] or [VENDOR] membership rule, [EMPIRICAL] return estimate or [HYPOTHESIS] about profitability is assumed. A match to a survivor screen cannot establish the author's motive or the size or direction of bias. No revisions, execution events or price statistics.

[OWNER] Budget 8192 tokens, grader timeout 300 seconds. The shared repeat harness compares both calls in the same process. Invariants are freeze_gate, point_in_time, frozen_rank and survivor_diagnosis.

## Candidate contract [OWNER]

Return exactly one fenced ```python block with no surrounding prose. Define audit(x) in Python 3, pure and repeatable, using builtins only. No imports, I/O, environment, network or processes. Use exact integers only, no floats or booleans. Return a dict with exactly the specified keys and native lists.

Audit a proposed validation backtest against a predeclared selection rule. Input x is a dict with these fields. Times are nonnegative integer nanoseconds on one clock.

* freeze_ns is the rule freeze time (-1 means absent). access_ns is first validation access, no later than any decision. Unless 0 <= freeze_ns < access_ns, immediately return {"status":"UNFROZEN","rows":[]} without auditing any decisions.
* ids lists all distinct positive integer instrument IDs across history. terminal is a unique subset still listed at study end. Use terminal only for diagnosis. k is a positive seat limit and floor a nonnegative liquidity minimum.
* events is an unordered list of full snapshots with keys id (from ids), event_time_ns, recv_time_ns, active (1 listed, 0 inactive), volume (nonnegative contracts). Receipt is at or after event time. Per ID and event time the content is unique, with identical retransmissions allowed. Inactive snapshots also describe periods before first listing.
* decisions is a nonempty unordered list of dicts with distinct decision_time_ns and used (the submitted set as a list of distinct IDs from ids, any order). Lists may otherwise be empty.

For each decision use only snapshots whose event and receipt times are both <= decision_time_ns. For each ID take the latest event time among those visible. State persists until replaced. If any ID lacks visible state, emit [decision_time_ns,"UNKNOWN",missing_ids,[],[],[]] with missing_ids ascending. Never infer inactivity from silence.

Otherwise rank active IDs with volume >= floor by descending volume then ascending numeric ID. Take the first k or all if fewer, yielding target. Separately restrict the eligible pool to terminal IDs BEFORE taking k to form the survivor counterfactual. Compare as sets. Emit [decision_time_ns,code,[],target,omitted,extra]. Keep target in rank order. Sort omitted (target minus used) and extra (used minus target) by ascending ID. Empty lists are [].

Use "MATCH" for exact target even if both screens agree. Otherwise use "SURVIVOR" for an exact survivor counterfactual, "SELECTION" for any other mismatch, including partial survivor matches. For example, if the ranked pool is [8,2,5], k is 2, terminal is [2,5] and used is [5,2], the row at time 30 is [30,"SURVIVOR",[],[8,2],[8],[5]].

Return {"status":s,"rows":rows} with all rows sorted by increasing decision time. Set s to "REJECT" for any SURVIVOR or SELECTION, else "ABSTAIN" for any UNKNOWN, else "PASS". A PASS concerns only this universe audit.
