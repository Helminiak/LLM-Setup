# OFEB-100 authorized coverage execution results — 2026-12-15

Owner authorization: comment 7667150812 updated 2026-12-15T17:59:30Z (28531 chars, sha256 26d3ac16a4a8faca…); request at commit b047fe2803934bc5d34a384b4e10ef9c62e81958. Scope reread 10 times from 13:05:56 through 15:20:56 ET: all ok=true, in_scope=true. Q28 parked pending Q28-09; Basalt excluded; GSQ used for all local model executions.

## Completed executions (10/10, one single-use coverage-only run each)

| Task | Card | Commit | Cases | Mutants | Worker min | Validator / receipt | First-line review |
|---|---|---|---:|---:|---:|---|---|
| q15 | t_a00003c4 | b01c111649338ec63953e522ebc6ce181d73c147 | 99→102 | 24→26 | 3.2 | PASS / PASS | RETURN_WITH_CORRECTION (8 findings) |
| q27 | t_5b9ec749 | fc401ef8266d8232bd5a5960463db6464c8dc3de | 20→25 | 20→25 | 3.5 | PASS / PASS | RETURN_WITH_CORRECTION (6) |
| q44 | t_d9d0c741 | 5a72b346abf8c7d9ca290c140b5d1bbd600677e9 | 29→35 | 28→35 | 4.7 | PASS / PASS | RETURN_WITH_CORRECTION (6) |
| q46 | t_ecec55e8 | a716aba14dd12794b07268d8a1a5ab4694d8304f | 24→29 | 15→19 | 12.9 | PASS / PASS | RETURN_WITH_CORRECTION (3) |
| q30 | t_e3d53d18 | 4e12db5ec47705cc238e3e8b38ee70f3c8ad3216 | 30→35 | 15→20 | 28.9 | PASS / PASS | RETURN_WITH_CORRECTION (5) |
| q39 | t_34efddba | 4a68bf45bc1f13c7860e280e24085ad767501c45 | 12→15 | 12→18 | 19.4 | PASS / PASS | RETURN_WITH_CORRECTION (3) |
| q48 | t_f521e2ca | ddaa4b3063174df601bb374ba1ec169f62cdab3f | 29→36 | 17→23 | 10.1 | PASS / PASS | RETURN_WITH_CORRECTION (5) |
| q49 | t_f2999838 | e4deafe4630c1009a423ebb4ff2765aeed02421e | 29→36 | 9→15 | 13.6 | PASS / PASS | RETURN_WITH_CORRECTION (3) |
| q87 | t_58a040ed | 26b1dcab277801c9a7fe7ed4993cb3e9dcdb118b | 63→70 | 21→26 | 7.2 | PASS / PASS | RETURN_WITH_CORRECTION (7) |
| q91 | t_96d1f475 | 58e03a5bb3fdad4fbc1d43f6fd2a10bee7ef3a08 | 75→79 | 38→42 | 14.7 | PASS / PASS | RETURN_WITH_CORRECTION (5) |

Totals: 45 material frozen-requirement findings executed; 52 cases added (410→462), 50 mutants added (199→249), 151 probes recorded; 10/10 VALIDATED PASS and receipt PASS; 10 independent commits pushed to `ofeb100/stage1`. No dispatch failures, voids or retries.

Acceptance: 0 new accepted assignments. Every corrected artifact received a mandatory first-line review and returned corrections: 51 new first-line findings remain (8/6/6/3/5/3/5/3/7/5 for q15/q27/q44/q46/q30/q39/q48/q49/q87/q91). No frontier audit was initiated because the mandatory first-line gate did not pass. Existing 26 frozen accepted assets are unchanged; protected Q14/Q20 and all HOLDs unchanged; board counts unchanged (blocked 2, done 41, ready 39, review 35, triage 1).

Disclosures: q39 `grader.py` changed only its EXPECTED oracle table entries as explicitly directed by package fix fields q39-01/03/04/05; AST comparison confirmed no other code changed; reference.py and spec.md untouched. q48 `alt_correct.py` changed one line for the qty type check explicitly named in package fix q48-03; reference.py, grader.py and spec.md untouched; this file was not in the package's allowed_paths but is not in frozen_paths and the fixture route could not pass ALT without it. Q28-09 remains unresolved.

Worker utilization and cost: GSQ single lane (`--parallel 1`) ran all 10 corrections sequentially from 13:03:13 to 15:13:31 ET; summed worker runtime 118.1 min over a 130.3 min worker span (90.6% lane occupancy); mandatory first-line reviews ran on the DeepSeek subscription lane and finished at 15:19:17 (total batch wall time 136.1 min). Basalt made 0 requests. No paid API calls, no new qualification/download, no production or infrastructure change. Token usage was not exposed in worker/first-line logs; no dollar cost was charged to metered APIs.

Remaining deficiencies (full first-line JSON preserved at `/home/joe/.local/state/ofeb100/firstline/<card>.json`):
- q15 (8): snapshot greatest-sequence selection vs timestamp; delta sequence/source ordering; delta session/source-time eligibility; long open exit_side=0; stale_state before exit_touched; exit_touched before unchanged; short null levels; event-time ordering.
- q27 (6): losing close realized P&L sign; FILLED vs CANCELLED when overfilled and active-cancel; short-to-flat average reset; short-to-long flip average; FILL before secondary SUBMIT; old CANCEL_ACK before REPLACE_REQUEST without ack.
- q44 (6): baseline session key for direction=-1/calendar; lookahead first/last only; impulse mixed directions; impulse sessions fixed 6; threshold boundaries one class; negative truncation only absorbed.
- q46 (3): transition timestamp `obs[i][0]`; budget<0 with warmup precedence; window==1 shortcut.
- q30 (5): negative gross unrealized; short average rational reduction; short stop-stress clamp; unlisted positive-leaves fill must not create working entry; long uncovered stop.
- q39 (3): EXIT_LONG expected-action branch; degenerate interval min==max; empty rules list.
- q48 (5): calendar qty type; calendar invalid branches; calendar stale/unknown statuses; outright sell positive forward; normal excess=0/net=0.
- q49 (3): revision priority at equal event_time with quality; late repeated snapshot copy receive filter; exact integer lots beyond 2**53.
- q87 (7): negative baseline session; integral floats on key fields; over-long rows; control_sum=0 with negative raw_sum; non-monotone baseline permutation; invalid/duplicate baseline rows on unrelated keys; non-adjacent duplicate event ids.
- q91 (5): calendar price_tick=0 correction delta; reversion chain max-rev equals min-rev; same-id missing-marker vs conflict precedence; integral floats on remaining integer fields; as_of=0 valid boundary.

Next action: no further autonomous execution is authorized. The 10 single-use authorizations are consumed; the 51 first-line findings require a new owner decision or clarification; Q28 remains parked pending Q28-09.
