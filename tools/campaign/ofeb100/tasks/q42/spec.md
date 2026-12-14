# Q42 — Was liquidity withdrawn ahead of a move, or did the quote merely roll?

[HYPOTHESIS] A withdrawal of near-touch depth precedes a move away from the withdrawn side. A depth drop caused by the quote itself moving to a new price level is a false positive, not a withdrawal. The task grades whether a candidate separates the two on a synthetic book; it does not grade the predictive belief.

## Provenance

[OWNER] No Q42 register row exists in EVIDENCE-REGISTER.md. Per the register's Q21-Q100 rule this task states explicitly: no register row; reuse and gap are stated inline below (E02, E01, E09).

E02 `flow_engine.py` `_detect_vacuum` computes summed bid+ask depth over five levels against a trailing depth history with a minimum sample floor, and confirms direction from tape delta, not from the withdrawn side; it does not establish per-side touch depth. E02 `_book_add` / `_book_sub` supply per-side touch depth. E01 `FLOW42-MATRIX.md` and E09 TTW LiquidityTracker are behavioural context only.

[OWNER] Reused: per-side touch depth from E02 `_book_add`/`_book_sub`, a trailing depth baseline with a minimum history floor, and direction-conditioned confirmation. Added here: the explicit quote-roll false-positive exclusion (a size drop at a new price level is not a withdrawal), an exact cross-multiplied depth ratio, absolute-time selection with an age filter on market observations only, and ES economics as integer cents. E02's percentile gates are not reused; every threshold here is a fixed synthetic constant chosen before fixtures. No vendor equivalence or superiority is claimed.

## Boundaries

[OWNER] All book and print records, clocks and thresholds are synthetic. No licensed market data, no account identifiers, no E07 markers (discovery or holdout). This is a market-observation exercise: no orders, capital or risk decisions. Times are absolute integer nanoseconds, so no calendar or DST logic is exercised.
[EXCHANGE] ES contract economics are used only to convert a price move into integer cents: one point = 5000 cents, outright tick = 1250 cents, calendar-spread tick = 250 cents. No wire layout, order priority or recovery rule is asserted.
[VENDOR] E01 Flow42 and E09 TTW LiquidityTracker outputs are a behavioural reference, never an oracle. No vendor threshold, state machine or classifier is implemented or scored.
[EMPIRICAL] No measured market performance is supplied. Thresholds are fixed synthetic constants, not measured quantiles.
[HYPOTHESIS] That a confirmed withdrawal predicts continuation is unvalidated and ungraded. The output reports only what the supplied snapshots and prints establish under the stated rules.

## Candidate contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `withdrawal(data)`. Use integer arithmetic only, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader invokes the entry point twice on fresh copies of each input in one process; both results must agree.

[OWNER] Input is a dict. All numbers are integers. Lists may be unordered. No key is missing.

- `instrument` is the string "ES" (outright) or "ES_SPREAD" (calendar spread).
- `decision_time_ns`, `max_age_ns`, `horizon_ns` are absolute time and two positive durations.
- `snapshots` is a list of `[t_ns, bid_px, ask_px, bid_sz, ask_sz]`. Prices are integer ticks with bid_px <= ask_px; sizes are nonnegative lots. These are market observations.
- `prints` is a list of `[t_ns, px]`: execution prints in integer ticks. These are execution reports, not market observations.

[OWNER] Apply these rules in order.

1. Retain only snapshots with `decision_time_ns - max_age_ns <= t_ns <= decision_time_ns`. Older snapshots are stale market observations and are discarded; later snapshots are not yet observable and are discarded. If none remain return an abstention with reason "STALE". Retain only prints with `decision_time_ns < t_ns <= decision_time_ns + horizon_ns`. Prints are execution reports: they are selected by this forward evaluation horizon only and are never discarded by the snapshot age filter.
2. Sort the retained snapshots by t_ns. If two retained snapshots share a t_ns, or two retained prints share a t_ns, return an abstention with reason "DUP".
3. Let `current` be the last retained snapshot in time order and `history` the earlier retained snapshots. If `len(history) < 4` return an abstention with reason "THIN".
4. For each side, with `c` the side size in `current`, `baseline_sum` the sum of that side's sizes over `history`, and `n = len(history)`, the side **dropped** iff `4 * c * n < baseline_sum` (strictly below one quarter of the history mean, compared by exact integer arithmetic; never use floats). Report `[c, baseline_sum, n]` for each side.
5. A dropped side is a **roll** iff that side's price in `current` differs from that side's price in the retained snapshot immediately preceding `current` (bid_px for BID, ask_px for ASK). A roll is the stated false positive classification: by this synthetic contract any price change on a dropped side is scored ROLL, without claiming that the snapshots distinguish a quote roll from a fully cancelled touch level; a complete withdrawal that moves the price is therefore scored ROLL and is a stated boundary of the contract. Remove every dropped side that is a roll before counting live sides.
   - No side dropped: state "NONE", reason "NO_DROP".
   - At least one side dropped and none is live: state "NONE", reason "ROLL".
   - Exactly one side is live: that side is the withdrawn side.
   - Two sides are live: return an abstention with reason "AMBIGUOUS".
6. The move reference is twice the mid of `current` in ticks: `mid2 = current.bid_px + current.ask_px`. With no retained prints the move is 0. Otherwise let `px` be the price of the retained print with greatest t_ns and `move_half = 2 * px - mid2` (in half-ticks). Using [EXCHANGE] economics, one half-tick is 625 cents for "ES" and 125 cents for "ES_SPREAD"; `move_cents = move_half * half_tick_cents`. The move is confirmed only if `abs(move_cents) >= 10000` and the price moved away from the withdrawn side: "BID" (liquidity pulled from the bid) confirms on `move_cents < 0`, "ASK" on `move_cents > 0`.
   - No retained print, or `abs(move_cents) < 10000`: state "NONE", reason "NO_MOVE".
   - `abs(move_cents) >= 10000` with the wrong sign: state "NONE", reason "WRONG_WAY".
   - Otherwise: state "ALERT", reason "MOVE".

[OWNER] Return exactly a dict with keys `state`, `reason`, `side`, `bid`, `ask`, `move`.

- `state` is "ALERT", "NONE" or "ABSTAIN".
- `reason` is "MOVE" for ALERT; one of "NO_DROP", "ROLL", "NO_MOVE", "WRONG_WAY" for NONE; one of "STALE", "DUP", "THIN", "AMBIGUOUS" for ABSTAIN. Abstention precedence is STALE, then DUP, then THIN, then AMBIGUOUS.
- `side` is "BID" or "ASK" only for ALERT, otherwise "NONE".
- `bid` and `ask` are `[c, baseline_sum, n]` on every non-abstention return and `[]` on every abstention.
- `move` is the signed integer cents of rule 6 on every non-abstention return (0 when there are no retained prints) and 0 on every abstention.

[OWNER] A confirmation reports evidence consistent with withdrawal ahead of a move. It does not assert that withdrawal caused the move or that either predicts future price.
