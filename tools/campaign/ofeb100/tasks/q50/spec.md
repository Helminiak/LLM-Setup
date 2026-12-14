# Q50 — Halt, reopen, and the state nobody told you about

[HYPOTHESIS] An ES feed can stop reporting its trading state at any point, and a halt is only over when a reopening auction says so. Reconstruct the authoritative session state from a status and market-observation tape, and report explicit ignorance where the tape does not settle the state.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `classify(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `classify` twice on fresh copies of each input in one process and compares both calls.

[OWNER] Input is a dict with the following keys. All numbers are integers. Event times are unique positive integers and events may be supplied in any order. Sequence numbers are unique positive integers. `reference_ticks` and observation prices are positive integer ticks; a reopening auction price and volume may be any integer.

- `instrument` is `"outright"` or `"calendar_spread"`; any other value is unknown.
- `reference_ticks` is the session reference price in ticks.
- `band_cents` is the maximum absolute deviation of an acceptable reopening auction price from `reference_ticks`, measured in integer cents.
- `events` is a list of records `[t, seq, kind, ...]`. `kind` is one of `"open"`, `"obs"`, `"halt"`, `"unknown"`, `"reopen"`, `"sync"`:
  - `[t, seq, "open"]` — authoritative notice that continuous trading is in effect.
  - `[t, seq, "obs", px]` — a market observation of the last price, in integer ticks.
  - `[t, seq, "halt", code]` — an authoritative halt notice. `code` is an opaque string token and affects no output.
  - `[t, seq, "unknown"]` — an authoritative notice that the venue state is not known.
  - `[t, seq, "reopen", price, volume]` — an authoritative reopening auction result, price in integer ticks, volume in lots.
  - `[t, seq, "sync", status]` — a recovery snapshot carrying the authoritative current state, where `status` is `"TRADING"`, `"HALTED"`, `"UNKNOWN"`, or any other string.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. Let `tick_cents` be 1250 for `"outright"` and 250 for `"calendar_spread"`. Prices are integer ticks, so a price is exactly `ticks * tick_cents` cents; a tick distance is exactly `ticks * tick_cents` cents.

[EXCHANGE] A sequence number that differs from its contiguous successor means records were missed and the stream cannot be trusted until a recovery snapshot arrives. The `"sync"` record is that recovery snapshot; no other record restores trust in the sequence.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "state": string, "unknown_cause": string, "halt_count": int, "reopen_cents": int, "reopen_volume": int, "max_move_cents": int}`.

1. If `band_cents < 1` or `reference_ticks < 1`, return `status` `"invalid"`.
2. Otherwise if `instrument` is neither `"outright"` nor `"calendar_spread"`, return `status` `"unknown_instrument"`.
   On either early return, `state` is `"UNKNOWN"`, `unknown_cause` is `""`, and the four integers are 0. Check `invalid` before `unknown_instrument`.
3. Otherwise sort `events` ascending by time. Before the first record the state is `"UNKNOWN"`, `unknown_cause` is `""`, the halt-in-force flag is false, the gap flag is false, `halt_count` is 0, `reopen_cents` and `reopen_volume` are 0, and `max_move_cents` is 0. There is no expected sequence number before the first record, so the first record never raises a gap.
4. Process each record in time order. The expected sequence number is the previous processed record's `seq` plus 1; after every record the expected number becomes that record's `seq` plus 1.
5. A `"sync"` record is exempt from the gap check and resets the stream: the gap flag becomes false, and `state`, `unknown_cause` and the halt-in-force flag become: for `"TRADING"` state `"TRADING"`, cause `""`, halt flag false; for `"HALTED"` state `"HALTED"`, cause `""`, halt flag true; for `"UNKNOWN"` or any other string state `"UNKNOWN"`, cause `"sync"`, halt flag false. A `"sync"` record changes no integer output.
6. For every other record, if its `seq` differs from the expected sequence number, set the gap flag true and set `state` `"UNKNOWN"` with `unknown_cause` `"gap"`. This happens before the record's own effect, except that a `"halt"` record then applies as in rule 7.
7. Record effects, in this precedence, each reading the flags as they stand after rule 6:
   - `"halt"` always applies: increment `halt_count`, set the halt flag true, and set `state` `"HALTED"` and `unknown_cause` `""`, even when the gap flag is true or the state was `"UNKNOWN"`. The gap flag is unchanged.
   - `"unknown"` sets `state` `"UNKNOWN"` and `unknown_cause` `"notice"`; it changes neither flag.
   - `"open"` sets `state` `"TRADING"` and `unknown_cause` `""` only if both the gap flag and the halt flag are false; otherwise the record has no effect at all.
   - `"obs"` never changes `state`, `unknown_cause` or either flag. It updates `max_move_cents` to the largest value so far of `abs(px - reference_ticks) * tick_cents`.
   - `"reopen"`: if the gap flag is true (including when this record raised it under rule 6) its own effect is skipped entirely, changing no field and recording nothing. Otherwise it is acceptable only if `price > 0`, `volume > 0`, and `abs(price - reference_ticks) * tick_cents <= band_cents`. An acceptable reopen sets `state` `"TRADING"`, `unknown_cause` `""`, the halt flag false, `reopen_cents` to `price * tick_cents`, and `reopen_volume` to `volume`; this releases a halt and is the only record besides `"sync"` that may clear the halt flag. Anything else (non-positive price or volume, or a distance strictly above `band_cents`) sets `state` `"UNKNOWN"` and `unknown_cause` `"auction"`, leaves the halt flag and gap flag unchanged, and records nothing. Equality at `band_cents` is acceptable.
8. After the final record, `status` is `"trading"` when `state` is `"TRADING"`, `"halted"` when `state` is `"HALTED"`, and `"unknown"` when `state` is `"UNKNOWN"`. `unknown_cause` is the cause recorded by the most recent event that set `state` `"UNKNOWN"`, cleared to `""` by any event that sets `state` `"TRADING"` or `"HALTED"`, and `""` from the start. An unknown state is never reported as trading or halted and is never resolved by a market observation, so an empty `events` list returns `status` `"unknown"`, `state` `"UNKNOWN"`, `unknown_cause` `""` and four zero integers; a tape of observations with no authoritative status does the same apart from `max_move_cents`.

[OWNER] `status` takes only `"invalid"`, `"unknown_instrument"`, `"trading"`, `"halted"`, `"unknown"`; `state` takes only `"TRADING"`, `"HALTED"`, `"UNKNOWN"`; `unknown_cause` takes only `""`, `"gap"`, `"notice"`, `"auction"`, `"sync"`. Precedence among early returns is `invalid`, then `unknown_instrument`. `reopen_cents`, `reopen_volume` and `max_move_cents` are non-negative integers in cents or lots; an accepted reopen is retained even if a later record moves the state away from `"TRADING"`.

[OWNER] Invariants named in `task.json` and exercised by the case set: `es_tick_economics` (tick size chosen by instrument, prices and distances converted in integer cents), `halt_persistence` (a halt applies even after a gap and is released only by an accepted reopen or a sync reporting trading), `unknown_state_abstention` (an unknown state is reported as unknown, never guessed as trading), `sequence_gap_recovery` (a non-contiguous sequence forces unknown and only sync restores trust), `reopen_acceptance_band` (band test in cents inclusive at equality, positive price and volume, ignored while the gap flag is set), `causal_time_order` (records processed in time order regardless of input order, observations never change state).

## Provenance

[OWNER] Q50 register entry — E01 `FLOW42-MATRIX.md` Auction Engine records session profile and 17-state classifier as PARTIAL / CUSTOM with the 17-state classifier recorded as **not built**; E06 `THEORY_OF_OPERATION.md` component dossier gives it a separate status classification with confidence and tape agreement. Neither is reused as a state model and this task does not implement, imitate or assert the Flow42 17-state classifier. E02 `flow_engine.py` supplies the project's point-in-time session discipline and causal sequencing: a state is advanced only by records already observed, and its session-boundary handling says so explicitly. E02 contains no halt or reopen mechanism, so none is claimed from it. E10 `rithmic-nt8-bridge` supplies the reconnect and reconciliation discipline for sequence handling and authoritative recovery; its wire semantics remain vendor-specific and are not reused. `BASELINE.md` supplies the exchange contract economics and the MDP 3.0 rule that a sequence gap means missed data must be recovered before trusting the stream.

[OWNER] Added here are the owner-defined synthetic status protocol, the three observable states with an explicit unknown that is never traded through, the latent halt-in-force flag that survives an unknown notice or gap, the halt count, the reopening auction acceptance band in integer cents, and the recovery snapshot. This adds nothing to E01 or E02 and makes no claim about exchange halt procedures. The exercise does not model auction price discovery, order books, indicative prices, or the conditions under which a venue halts.

## Boundaries

[OWNER] All packets, tapes, instruments, bands and records are synthetic. No real licensed market data, marker corpus, discovery or holdout records are used. This task controls no orders or capital.
[EXCHANGE] ES point value, outright minimum tick and calendar-spread minimum tick follow the CME ES contract specification recorded in `BASELINE.md`. The sequence-contiguity rule follows the MDP 3.0 property recorded there. No halt procedure, halt duration, price band, auction uncrossing rule or status message layout is asserted as exchange behaviour.
[VENDOR] E01 Auction Engine and E06 dossiers are context only. No Flow42 or TTW detector equivalence, no 17-state classifier and no superiority are claimed; the state machine here is ours and the event kinds are a synthetic protocol.
[EMPIRICAL] No measured halt frequency, reopen slippage, sequence-gap rate or auction distribution is supplied.
[HYPOTHESIS] That an unknown state should block trading and that a reopening auction within the reference band is the only trustworthy release are owner risk policies, not market laws or measured outcomes.
