# Q57 — Could the omitted fades overturn the claim?

[HYPOTHESIS] Fading absorption beats a direction-matched baseline robustly at both stops. A desk cites a subset of the frozen event ledger. Audit the claim on the entire ledger and expose the strongest session deletion challenge.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining audit(packet). Use integer arithmetic only, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader compares both calls on fresh copies of each input in one process.

[OWNER] Input is a dict with the following keys. All numbers are integers. Lists may be unordered. IDs and session numbers are positive. Times are seconds on one clock.

- freeze and opened give the definition lock and first validation access times.
- roster is the authoritative list of [id, session, absorbed_aggressor, signal, known]. IDs are unique. Aggressor is -1 or 1. known is the latest feature availability time. Signals are already thinned and span synthetic validation sessions only.
- cited is a unique subset of roster IDs used in the desk report, possibly empty.
- outcomes contains [id, stop, net] and bases contains [session, direction, stop, baseline_net]. Values are already net of costs in half-tick units. Each lookup key occurs at most once. Direction is -1 or 1. Ignore unrelated keys.
- inference contains [stop, block, bh] for each stop exactly once. Flags 0/1 attest whether the upstream full-ledger analysis used E04 session-block intervals and reported BH-adjusted values respectively. These are method receipts, independent of statistical significance.

[OWNER] Apply these rules in order. Return exactly {"status": string, "omitted": list, "tests": list}. For each early return both lists are empty.

1. Unless freeze < opened return "unfrozen" before consulting validation records.
2. If any roster known > signal return "lookahead".
3. If either receipt flag is 0 at either stop return "method".
4. For each roster ID at each stop (8 and 12 ticks), subtract its own session's baseline for the **opposite** of absorbed_aggressor from event net. If any required outcome or matched baseline is absent return "missing". Never impute or discard an unmatched event.
5. If fewer than 30 roster IDs or fewer than 6 represented sessions return "thin". Otherwise omitted is the ascending list of all uncited roster IDs. Citation affects only this list.

[OWNER] Compute tests in stop order 8 then 12 over all roster IDs. Each test is [stop, total, worst_session, remaining_total, remaining_count, positive, eligible, failures].

- total is summed excess. Delete each entire session in turn. Choose the deletion giving the smallest remaining event-weighted mean excess by exact cross multiplication, breaking ties by smallest deleted session number. Report that session and the raw remaining sum and count without reducing.
- eligible counts sessions with at least 3 events. positive counts eligible sessions with strictly positive summed excess. All sessions contribute to total and deletions.
- failures lists every applicable string in this order. Include "pool" for total <= 0, "loso" for remaining_total <= 0, "breadth" for zero eligible or 10 * positive < 7 * eligible. Use exact signs and ratios before display rounding.
- Return "refuted" if either test has failures, otherwise "survives". Both tests are mandatory even if the first fails. These are the only outputs.

## Provenance

[OWNER] Q57 register entry — E01 FLOW42-MATRIX.md AbsorptionMap (partial coverage) and E05 THEORY_OF_OPERATION.md Flow42AbsorptionMap provide context only. E02 flow_engine.py _detect_absorption supplies the causal aggressor concept. E03 label_outcomes.py absorption_fade and base[(S,d)] supply direction and same-session matching. Take pre-thinned net labels as given. E04 aggregate.py analyse supplies default sample floors, event weighting, deletion means, breadth and the all-stop screen. Its freeze gate precedes validation access. Its bootstrap samples sessions then events for 2000 draws and its executable BH loop operates within stop. Both are reported, neither gates by significance.

[OWNER] Added here are the citation reconciliation, explicit time and method checks, complete-pair requirement, exact unrounded comparisons and deletion witness. The exercise audits method receipts and reconstructs screen arithmetic. It does not regenerate intervals, correct a variant family or rank a shortlist.

## Boundaries

[OWNER] All records, clocks and receipts are synthetic. No marker data, holdout data or pilot sessions are used. This research audit controls no orders or capital.
[EXCHANGE] No exchange protocol or contract economics are asserted.
[VENDOR] No commercial detector equivalence or superiority is assumed.
[EMPIRICAL] No observed market performance is supplied.
[HYPOTHESIS] Refutation means failure of the stated finite-sample robustness claim. Survival does not establish future profitability.
