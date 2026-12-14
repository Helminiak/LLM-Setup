# Q100 — An end-to-end decision under incomplete evidence with an explicit abstention

[HYPOTHESIS] A decision rule must not convert missing evidence into a guess. When the authoritative state is unknown, when the evidence set is contaminated by its own selection, or when the stated rule was never exercised on the available sample, the only honest output is an explicit abstention. Abstention is not the same result as "no trade because the signal was weak": abstention means the evidence cannot support any decision, while no_trade means the evidence was sufficient and the decision rule itself declined to act. An implementation that always decides is unsafe; an implementation that abstains whenever any input is imperfect is also wrong when the packet is in fact sufficient.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `decide(packet)`. Use integer arithmetic only: no floats, no division yielding a float, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `decide` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with exactly these nine keys. Every number is a JSON integer; a JSON boolean is not an integer.

- `authority` is the string `"known"` or `"unknown"`; anything else (including a non-string) is invalid. `"known"` means an authoritative position statement exists; `"unknown"` means it does not.
- `authoritative_position` is a signed integer number of contracts (long positive, short negative). It is valid for any integer, and is only actionable when `authority == "known"` and no orders are in flight.
- `orders_in_flight` is an integer `>= 0`: the number of working orders whose fills could still change the authoritative position.
- `observations` is a non-empty list of five-element rows `[obs_id, signal, outcome_cents, selected, outcome_conditioned]`:
  - `obs_id` is an integer `>= 0`, unique across the list;
  - `signal` is an integer directional signal for that observation (positive long, negative short, zero flat);
  - `outcome_cents` is a signed integer market move in cents over the observation window: positive when the price rose, negative when it fell. It is a directional market move, **not** the realised profit or loss of a position. A negative `outcome_cents` on a `signal > 0` row is unfavourable long evidence; a negative `outcome_cents` on a `signal < 0` row is favourable short evidence;
  - `selected` is `0` or `1`: whether the observation was included in the evidence sample that produced the claim;
  - `outcome_conditioned` is `0` or `1`: whether the observation was included in that sample because of its outcome. A selected row with `outcome_conditioned == 1` contaminates the whole result; an unselected row is not part of the evidence and does not contaminate it.
- `min_selected` is an integer `>= 1`, the minimum number of selected observations required for the evidence sample to be usable.
- `min_exercised` is an integer `>= 1`, the minimum number of selected observations on which the stated rule actually fired.
- `trigger_magnitude` is an integer `>= 0`. A selected observation is **exercised** when its `signal != 0` and `abs(signal) >= trigger_magnitude`. Equality fires; a zero signal never fires even when `trigger_magnitude == 0`.
- `decision_cents` is an integer `>= 0`, the minimum absolute directional edge in cents the rule requires before acting.
- `current_signal` is the signed integer signal at decision time (positive long, negative short, zero flat).

[OWNER] Apply these rules in order. Return exactly `{"status": string, "reason": string, "selected_count": int, "exercised_count": int, "long_edge_cents": int, "short_edge_cents": int, "edge_cents": int, "decision_cents": int, "recommended_position": int}`. No other keys, no strings in integer fields.

1. **Invalid inputs.** If any of the following holds, return `status="invalid"`, `reason="invalid_input"`, and every integer field `0`. Every non-conforming input must return this dict and must not raise. Conditions, each independently sufficient:
   - `packet` is not a dict;
   - any required key `authority`, `authoritative_position`, `orders_in_flight`, `observations`, `min_selected`, `min_exercised`, `trigger_magnitude`, `decision_cents`, `current_signal` is missing, or an unknown extra key is present;
   - `authority` is not a string or is not one of `"known"`, `"unknown"`;
   - `authoritative_position` is not an integer (including a boolean);
   - `orders_in_flight` is not an integer (including a boolean) or is negative;
   - `min_selected` is not an integer (including a boolean) or is `< 1`;
   - `min_exercised` is not an integer (including a boolean) or is `< 1`;
   - `trigger_magnitude` is not an integer (including a boolean) or is negative;
   - `decision_cents` is not an integer (including a boolean) or is negative;
   - `current_signal` is not an integer (including a boolean);
   - `observations` is not a list or is empty;
   - an observation row is not a list of exactly five elements;
   - `obs_id` is not an integer (including a boolean), is negative, or repeats an earlier `obs_id`;
   - `signal` is not an integer (including a boolean);
   - `outcome_cents` is not an integer (including a boolean);
   - `selected` is not an integer (including a boolean) or is not `0` or `1`;
   - `outcome_conditioned` is not an integer (including a boolean) or is not `0` or `1`.
2. **Evidence accounting.** Over all selected rows (`selected == 1`):
   - `selected_count` is the number of selected rows;
   - `exercised_count` is the number of selected rows with `signal != 0` and `abs(signal) >= trigger_magnitude`;
   - `long_edge_cents` is the sum of `outcome_cents` over exercised selected rows with `signal > 0`;
   - `short_edge_cents` is the sum of `outcome_cents` over exercised selected rows with `signal < 0`;
   - `edge_cents = long_edge_cents - short_edge_cents`, the direction-adjusted evidence edge. Because `outcome_cents` is a signed market move, a negative move on a long-signal row subtracts from `long_edge_cents`, while a negative move on a short-signal row subtracts from `short_edge_cents` and therefore adds to `edge_cents`. `edge_cents` is signed market-direction evidence, not the P&L of any position: a losing long observation is evidence against long and for short, never a reason by itself to open a short.
   Unselected rows contribute to no count and no edge. Row order does not affect any field.
3. **Incomplete-evidence abstention.** Return `status="abstain"` with every integer field `0` and the first applicable reason, in this precedence order:
   - `authority != "known"` or `orders_in_flight != 0` → `reason="authoritative_state_unknown"`;
   - any selected row has `outcome_conditioned == 1` → `reason="selection_contaminated"`;
   - `selected_count < min_selected` → `reason="insufficient_selection"`;
   - `exercised_count < min_exercised` → `reason="rule_unexercised"`.
   Equality at either floor is admissible, not insufficient; exactly `min_selected` selected rows and exactly `min_exercised` exercised rows pass. Exit at the first gate that applies. An invalid packet is invalid before any abstention gate.
4. **Decision.** Otherwise the packet is sufficient and `recommended_position` is reported:
   - `decision_cents` echoes the input threshold;
   - if `current_signal == 0` → `status="no_trade"`, `reason="signal_zero"`, `recommended_position = authoritative_position`;
   - if `current_signal > 0` and `edge_cents > decision_cents` → `status="trade_long"`, `reason="edge_above_threshold"`, `recommended_position = authoritative_position + 1`;
   - if `current_signal > 0` and `edge_cents == decision_cents` → `status="no_trade"`, `reason="threshold_equality"`, `recommended_position = authoritative_position`;
   - if `current_signal > 0` and `edge_cents < decision_cents` → `status="no_trade"`, `reason="threshold_not_met"`, `recommended_position = authoritative_position`;
   - if `current_signal < 0` and `edge_cents < -decision_cents` → `status="trade_short"`, `reason="edge_above_threshold"`, `recommended_position = authoritative_position - 1`;
   - if `current_signal < 0` and `edge_cents == -decision_cents` → `status="no_trade"`, `reason="threshold_equality"`, `recommended_position = authoritative_position`;
   - if `current_signal < 0` and `edge_cents > -decision_cents` → `status="no_trade"`, `reason="threshold_not_met"`, `recommended_position = authoritative_position`.
   Both sides of the threshold are tested: equality is not above threshold, one cent beyond it is. A zero edge with a zero threshold is equality, not a trade.

[OWNER] `status` takes only `"invalid"`, `"abstain"`, `"no_trade"`, `"trade_long"`, `"trade_short"`. `reason` takes only `"invalid_input"`, `"authoritative_state_unknown"`, `"selection_contaminated"`, `"insufficient_selection"`, `"rule_unexercised"`, `"signal_zero"`, `"threshold_equality"`, `"threshold_not_met"`, `"edge_above_threshold"`. An abstention is distinct from a `no_trade` decision and must never be collapsed into it: `no_trade` reports the sufficient-evidence counts and leaves the position unchanged, while `abstain` reports zeros because no decision was supported. The result must be independent of the order of `observations` and identical when the same packet is replayed in a fresh call.

## Provenance

[OWNER] No evidence-register Q-row exists for Q100: the register's assignment table (EVIDENCE-REGISTER.md section 2) has rows for Q01–Q20 only. No row is invented for Q100; reuse and gap are stated inline here. E04 (`aggregate.py`, the predeclared F4 screen) is reused as methodology only: explicit minimum sample floors fixed before interpretation and no imputation of missing observations — reused here as the `min_selected` and `min_exercised` floors and the explicit `decision_cents` threshold. E02 (`flow_engine.py`) point-in-time state discipline is context for the authoritative-state gate only; no engine field, wire format or capture is asserted. E10 (Rithmic bridge) motivates treating in-flight orders as unsettled authoritative state but its protocol is not modelled. E01/E05 Flow42 theory-of-operation material is context only, never an oracle. E03 (`label_outcomes.py`) is **not** cited for any arithmetic here: it works in float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and has no integer-cent accounting and no calendar-spread handling. Integer-cent discipline, the 5000-cent point value and the 1250/250 outright/spread ES tick split are `[OWNER]`/`[EXCHANGE]` campaign rules, never an E03 capability; this task's `outcome_cents` is an `[OWNER]` signed market-move unit in cents, never a position P&L, and exercises no tick arithmetic.

[OWNER] Added here and owned by this task: the synthetic decision packet, the authoritative-state gate over `authority` and `orders_in_flight`, the selected/outcome_conditioned contamination flag, the rule-exercise trigger magnitude with its equality boundary, the directional edge accounting and integer-cent decision threshold, the closed status and reason vocabularies, the precedence invalid > authoritative_state_unknown > selection_contaminated > insufficient_selection > rule_unexercised > decision, and the binding separation of explicit `abstain` from `no_trade`. This exercise controls no orders or capital.

## Boundaries

[OWNER] All packets, positions, orders in flight, observation ids, signals, outcome cents, selection flags, floors and thresholds are synthetic. No real account, order, licensed market data, absorption marker corpus, discovery or holdout records (the 55/74 split) are used. This decision exercise routes no orders and controls no capital.
[EXCHANGE] No exchange protocol, contract economics or tick arithmetic is asserted. Integer cents, the 5000-cent ES point value and the 1250/250 outright/spread tick split recorded in BASELINE.md are `[OWNER]`/`[EXCHANGE]` campaign rules referenced only for accounting discipline, never attributed to E03, and are not exercised by the task's synthetic cents arithmetic.
[VENDOR] No Flow42, TTW, Bookmap or Rithmic behaviour is asserted, approximated or compared; no vendor artifact is an oracle.
[EMPIRICAL] No measured edge, outcome-move distribution, sample floor or threshold is supplied; every value is a per-packet input, not a calibrated constant.
[HYPOTHESIS] That unknown authoritative state, outcome-conditioned selection, and an unexercised rule each invalidate a decision, and that abstention must be separated from a weak-signal no-trade, are stated requirements of this synthetic exercise; the task grades faithful application of them and makes no claim that any real signal is profitable.
