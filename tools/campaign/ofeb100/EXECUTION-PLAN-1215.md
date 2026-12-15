# OFEB-100 authorized executions — pre-execution packet (2026-12-15)

Authority: owner scope comment 7667150812 amended 2026-12-15T08:31:15Z (D1/D2/D3 narrow exceptions). Source HEAD before execution: `16f69c0c5dbfd13fc498d0bc3bba09889d08a03e`. Deterministic CPU validation first, local qualified GPU workers (Basalt default, GSQ concurrent), subscription reserved for mandatory first-line review/escalation. This plan was written before any worker execution; exact artifact digests and reference hashes are recorded per card in `EXECUTION-PLAN-1215.json`.

## D1 — adaptive coverage

Eligible: q15, q44, q46 (Claude collaboration evidence exact in `CLAUDE-JOIN.md` lines 26/30; existing valid codex_guided escalation). PARKED: q78 — CLAUDE-JOIN.md contains no q78 collaboration (Codex-only guidance); mandatory Claude prerequisite unsatisfied, so no run and no authorization. Protected HOLDs q14/q20 untouched.

### q15 (`t_a00003c4`) — eligible — 6 current lifecycle findings (artifact digest `8ca81093b04c6851`, ref `1c97bd25fe1edafc`)
Run count before: 5; latest first-line 2026-12-14T18:56:05 RETURN_WITH_CORRECTION (matches current: True).
- F1: Eligible snapshot selection must use the greatest sequence, even when event input order differs from sequence order.
  - fix: Add a case whose eligible same-session snapshots appear in input order with a lower sequence last (e.g. reuse the two snapshots from recovery_snapshot_restores_at_age_limit, seq 53 listed before seq 50, with differing groups), with expected computed from snapshot seq 53.
  - RED: python3 - <<'PY'
from pathlib import Path; import subprocess,tempfile,sys,json
b=Path('/home/joe/LLM-Setup/tools/campaign/ofeb100/tasks/q15')
s=(b/'reference.py').read_text().replace('watermark = max(snapshots)', "watermark = [e for e in data['events'] if e['kind']=='snapshot' and e['session']==session['id'] and session['open_ns']<=e['event_time_ns']<=decision and e['recv_time_ns']<=decision][-1]['seq']")
with tempfile.TemporaryDirectory() as w:
 Path(w,'model_output.txt').write_text('```python\n'+s+'\n```')
 r=json.loads(subprocess.run([sys.executable,'-ISB',str(b/'grader.py'),'.'],cwd=w,capture_output=True,text=True).stdout)
 print(r['verdict'],len(r['failed']),r['planned'],r['failed'][:2])
PY
actual: pass 0 186 []
  - GREEN: After adding case snapshot_greatest_sequence_not_input_order, rerun the same command; assert r['verdict']=='reject' and 'snapshot_greatest_sequence_not_input_order' in [f[0] for f in r['failed']].
- F2: A flat position reconciles only when the exit side AND each of stop_qty and target_qty are zero AND both levels are null; each leaf quantity must be checked independently.
  - fix: Add flat_stop_qty_without_exit_or_level and flat_target_qty_without_exit_or_level cases: qty=0, exit_side=0, stop_ticks=target_ticks=null, one of stop_qty/target_qty=1; expected action=block reason=protection_mismatch with the six P&L amounts (flat unrealized zero) and remaining_risk_cents=null.
  - RED: python3 - <<'PY'
from pathlib import Path; import subprocess,tempfile,sys,json
b=Path('/home/joe/LLM-Setup/tools/campaign/ofeb100/tasks/q15')
s=(b/'reference.py').read_text().replace('protection["exit_side"] == protection["stop_qty"] == protection["target_qty"] == 0', 'protection["exit_side"] == protection["stop_qty"] == 0')
with tempfile.TemporaryDirectory() as w:
 Path(w,'model_output.txt').write_text('```python\n'+s+'\n```')
 r=json.loads(subprocess.run([sys.executable,'-ISB',str(b/'grader.py'),'.'],cwd=w,capture_output=True,text=True).stdout)
 print(r['verdict'],len(r['failed']),r['planned'],r['failed'][:2])
PY
actual: pass 0 186 [] (the symmetric mutant dropping stop_qty also yields pass 0 186 [])
  - GREEN: After adding the two cases, rerun the same command and the symmetric stop_qty mutant; assert both return reject and name their respective new case in failed.
- F3: For an open short position the exit side must oppose the position (+1 buy); exit_side=-1 (sell, same direction as the short) must trigger protection_mismatch.
  - fix: Add a short open-position case with exit_side=-1, correct stop_qty=target_qty=abs(qty), and non-null levels; expected action=block reason=protection_mismatch with six P&L values and remaining_risk_cents=null.
  - RED: python3 - <<'PY'
from pathlib import Path; import subprocess,tempfile,sys,json
b=Path('/home/joe/LLM-Setup/tools/campaign/ofeb100/tasks/q15')
s=(b/'reference.py').read_text().replace('return (protection["exit_side"] == -direction\n            and protection["stop_qty"] == qty and protection["target_qty"] == qty', 'return ((protection["exit_side"] == -1 if direction == 1 else protection["exit_side"] != 0)\n            and protection["stop_qty"] == qty and protection["target_qty"] == qty')
with tempfile.TemporaryDirectory() as w:
 Path(w,'model_output.txt').write_text('```python\n'+s+'\n```')
 r=json.loads(subprocess.run([sys.executable,'-ISB',str(b/'grader.py'),'.'],cwd=w,capture_output=True,text=True).stdout)
 print(r['verdict'],len(r['failed']),r['planned'],r['failed'][:2])
PY
actual: pass 0 186 []
  - GREEN: After adding case short_exit_side_same_direction_mismatch, rerun the same command; assert reject with that case name in failed.
- F4: Eligible deltas with sequence strictly below the snapshot watermark must be discarded.
  - fix: Add a case with an eligible snapshot at seq 50 plus an eligible delta at seq 49 whose groups would change reconciliation or levels if applied; expected computed from the snapshot replay alone (matching the reference).
  - RED: python3 - <<'PY'
from pathlib import Path; import subprocess,tempfile,sys,json
b=Path('/home/joe/LLM-Setup/tools/campaign/ofeb100/tasks/q15')
s=(b/'reference.py').read_text().replace('    state = dict(snapshots[watermark])\n    next_seq = watermark + 1', '    state = dict(snapshots[watermark])\n    for seq in sorted(seq for seq in deltas if seq < watermark):\n        state.update(deltas[seq])\n    next_seq = watermark + 1')
with tempfile.TemporaryDirectory() as w:
 Path(w,'model_output.txt').write_text('```python\n'+s+'\n```')
 r=json.loads(subprocess.run([sys.executable,'-ISB',str(b/'grader.py'),'.'],cwd=w,capture_output=True,text=True).stdout)
 print(r['verdict'],len(r['failed']),r['planned'],r['failed'][:2])
PY
actual: pass 0 186 []
  - GREEN: After adding case older_delta_below_snapshot_watermark_discarded, rerun the same command; assert reject and that case name in failed.
- F5: Event eligibility allows source time to exceed receive time (synthetic clock skew); an event must not be rejected merely because event_time_ns > recv_time_ns.
  - fix: Add a case with an eligible event whose event_time_ns > recv_time_ns (both <= decision_time_ns, source time inside the selected session, observed_ns <= event_time_ns), where that event supplies the state; expected equals the same decision without the skew (e.g. adjusted/hold).
  - RED: python3 - <<'PY'
from pathlib import Path; import subprocess,tempfile,sys,json
b=Path('/home/joe/LLM-Setup/tools/campaign/ofeb100/tasks/q15')
s=(b/'reference.py').read_text().replace('if event["recv_time_ns"] > decision:', 'if event["recv_time_ns"] > decision or event["event_time_ns"] > event["recv_time_ns"]:')
with tempfile.TemporaryDirectory() as w:
 Path(w,'model_output.txt').write_text('```python\n'+s+'\n```')
 r=json.loads(subprocess.run([sys.executable,'-ISB',str(b/'grader.py'),'.'],cwd=w,capture_output=True,text=True).stdout)
 print(r['verdict'],len(r['failed']),r['planned'],r['failed'][:2])
PY
actual: pass 0 186 []
  - GREEN: After adding case skewed_event_source_after_receive_is_eligible, rerun the same command; assert reject with that case name in failed.
- F6: The candidate-facing assignment prompt must include the required Provenance and Boundaries sections and match spec.md.
  - fix: Regenerate task.json prompt from current spec.md so the shipped prompt carries the same Grading, Provenance and Boundaries text.
  - RED: python3 -c "import json; p=json.load(open('/home/joe/LLM-Setup/tools/campaign/ofeb100/tasks/q15/task.json'))['prompt']; print('Provenance' in p, 'Boundaries' in p)"
actual: False False
  - GREEN: Rerun the same command and assert it prints True True.

### q44 (`t_d9d0c741`) — eligible — 9 current lifecycle findings (artifact digest `ddcf434f73b90145`, ref `dc4ba080f31420cd`)
Run count before: 5; latest first-line 2026-12-14T22:15:55 RETURN_WITH_CORRECTION (matches current: True).
- F1: Rule 1 must return lookahead for a late burst in any class even when every baseline is present and both classes meet the sample floors.
  - fix: Add a fixture copied from exact_samples_and_sessions_boundary.json with one absorbed burst's known_time set to signal_time+1, all baselines present and classes thick (30 bursts/6 sessions each), expected {status:'lookahead',classes:[]}; add corresponding case and mutants.
  - RED: python3 tools/campaign/ofeb100/tasks/q44/grader.py /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q44_firstline/m1_lookahead_only_with_missing -> {"planned":40,"assertions":40,"failed":[],"verdict":"pass"}; on the constructed thick lookahead packet reference returns status lookahead while m1 and m9 return the discriminated class rows.
  - GREEN: After adding the fixture/case, run python3 tools/campaign/ofeb100/validate_assignment.py q44; assert REFERENCE PASS and both m1/m9 CAUGHT (grader reject mismatch on the new case).
- F2: Rule 1 triggers only on known_time > signal_time; earlier or equal known_time is legal.
  - fix: Add a fixture copied from exact_samples_and_sessions_boundary.json with one burst known_time=signal_time-5 and expected identical to the original discriminated result; keep equality coverage.
  - RED: python3 tools/campaign/ofeb100/tasks/q44/grader.py .../m2_lookahead_neq -> {"planned":40,"assertions":40,"failed":[],"verdict":"pass"}; constructed packet: reference status discriminated, m2 status lookahead.
  - GREEN: Run validate_assignment.py q44 after adding the earlier-time fixture; assert m2 CAUGHT and reference PASS.
- F3: The 6-distinct-session floor applies to both named classes, not only absorbed.
  - fix: Add impulse_sessions_five_of_six as a copy of sessions_five_of_six.json with absorbed/impulse labels swapped, expected {status:'thin',classes:[]}.
  - RED: python3 tools/campaign/ofeb100/tasks/q44/grader.py .../m3_sessions_absorbed_only -> {"planned":40,"assertions":40,"failed":[],"verdict":"pass"}; on swapped fixture reference status thin vs mutant discriminated.
  - GREEN: After adding the swapped fixture/case run validate_assignment.py q44; assert reference PASS and session-floor mutant CAUGHT.
- F4: Rule 3 tests both classes: an absent class has zero bursts and zero sessions and must yield thin, including when absorbed is the absent class.
  - fix: Add absorbed_class_absent as a copy of impulse_class_absent.json with every burst's cls changed to impulse, expected {status:'thin',classes:[]}.
  - RED: python3 tools/campaign/ofeb100/tasks/q44/grader.py .../m4_absent_absorbed_skip -> {"planned":40,"assertions":40,"failed":[],"verdict":"pass"}; on swapped fixture reference status thin vs mutant status indistinct with one class row.
  - GREEN: After adding the absorbed-absent fixture/case run validate_assignment.py q44; assert reference PASS and the skip-empty-absorbed mutant CAUGHT.
- F5: Rule 5 returns discriminated whenever the two class verdicts are one cont and one rev, regardless of which class holds which verdict.
  - fix: Add discriminated_absorbed_cont_impulse_rev as a copy of absorbed_rev_impulse_cont.json with class labels swapped and expected class rows swapped accordingly (absorbed cont, impulse rev, status discriminated).
  - RED: python3 tools/campaign/ofeb100/tasks/q44/grader.py .../m5_verdict_position_specific -> {"planned":40,"assertions":40,"failed":[],"verdict":"pass"}; on swapped fixture reference status discriminated vs mutant status indistinct.
  - GREEN: After adding the swapped-verdict fixture/case run validate_assignment.py q44; assert reference PASS and the position-specific verdict mutant CAUGHT.
- F6: A baseline row matches a burst on session, direction and book, so the baseline value must be looked up per book, not only check existence per book.
  - fix: Add a mixed-book fixture (copy of short_direction_calendar_and_outright.json with calendar baseline_ticks set to a value different from outright, e.g. 5, and expected regenerated from the spec/reference), or modify the existing fixture similarly and update its expected values.
  - RED: python3 tools/campaign/ofeb100/tasks/q44/grader.py .../m6_book_ignored_value -> {"planned":40,"assertions":40,"failed":[],"verdict":"pass"}; on the differentiated-book fixture reference absorbed excess_ticks -64/stat -100 vs mutant +32/stat -80.
  - GREEN: After adding the differentiated-book fixture/case run validate_assignment.py q44; assert reference PASS and the book-ignoring-value mutant CAUGHT.
- F7: Baseline values are fixture data for every direction; direction=-1 bursts must use their matched baseline_ticks, not a hardcoded -1.
  - fix: Add a direction=-1 fixture with baseline_ticks != -1 (e.g. copy calendar_only_direction_negative.json with all baseline_ticks=2 and expected regenerated from the spec/reference); alternatively add varying direction=-1 baselines across sessions.
  - RED: python3 tools/campaign/ofeb100/tasks/q44/grader.py .../m7_direction_minus1_hardcoded -> {"planned":40,"assertions":40,"failed":[],"verdict":"pass"}; on the baseline=2 fixture reference absorbed excess_ticks -64 vs mutant +32.
  - GREEN: After adding the non-(-1) direction=-1 fixture/case run validate_assignment.py q44; assert reference PASS and the hardcoded-minus-one mutant CAUGHT.
- F8: Lists may be unordered, so results must be invariant to burst ordering.
  - fix: Add unordered_bursts_positive as a copy of absorbed_rev_impulse_cont.json with bursts interleaved (e.g. alternating absorbed and impulse rows) and expected identical to the original case; optionally also shuffle baseline rows.
  - RED: python3 tools/campaign/ofeb100/tasks/q44/grader.py .../m8_order_prefix -> {"planned":40,"assertions":40,"failed":[],"verdict":"pass"}; on the interleaved packet reference status discriminated vs mutant status thin.
  - GREEN: After adding the interleaved fixture/case run validate_assignment.py q44; assert reference PASS and the prefix-order mutant CAUGHT.
- F9: Rule 2 returns missing when any burst lacks its (session,direction,book) baseline, including when the only unmatched burst is in absorbed.
  - fix: Add missing_absorbed_only as a copy of exact_samples_and_sessions_boundary.json where one absorbed burst's session is changed to 17 with no baseline row, keeping absorbed at 30 bursts/6+ sessions and impulse complete; expected {status:'missing',classes:[]}.
  - RED: python3 tools/campaign/ofeb100/tasks/q44/grader.py .../m10_missing_impulse_only -> {"planned":40,"assertions":40,"failed":[],"verdict":"pass"}; on the constructed packet reference returns status missing vs mutant KeyError (17, 1, 'outright').
  - GREEN: After adding the absorbed-only-missing fixture/case run validate_assignment.py q44; assert reference PASS and the impulse-only missing check mutant CAUGHT.

### q46 (`t_ecec55e8`) — eligible — 2 current lifecycle findings (artifact digest `c7fd64319ef56cd6`, ref `545f78192708a5e1`)
Run count before: 5; latest first-line 2026-12-14T22:15:56 RETURN_WITH_CORRECTION (matches current: True).
- F1: Rule 1 invalidates only window < 1, so window == 1 must be accepted and evaluated (single-observation window yields range 0); no case exercises window == 1.
  - fix: Add a boundary fixture with window=1 (e.g. leg outright, window 1, enter 5000, exit 2500, budget 0, obs [[1,100]]) expecting status ok, regime low, entries 0, max_range_cents 0, transitions [], plus an independently authored mutant rejecting window<=1 (violates window_floor_valid).
  - RED: python3 - <<'EOF' ... reference.py with 'if window <= 1 or ...' graded against cases.json -> 'mutant window<=1 invalid: mismatches 0 of 22'
  - GREEN: validate_assignment.py q46 reports the new window=1 case failing for the window<=1 mutant and passing for reference/alt_correct; reference(classify)({'leg':'outright','window':1,'enter_cents':5000,'exit_cents':2500,'budget':0,'obs':[[1,100]]}) == {'status':'ok','regime':'low','entries':0,'max_range_cents':0,'transitions':[]}
- F2: Rule 6 sets status 'budget_exceeded' iff entries > budget with equality within budget; a zero budget with one or more entries must be budget_exceeded, but no case pairs budget=0 with entries>0.
  - fix: Add a negative fixture with budget=0 and one low-to-high entry (e.g. leg outright, window 2, enter_cents 5000, exit_cents 2500, budget 0, obs [[1,100],[2,104]]) expecting status budget_exceeded, regime high, entries 1, max_range_cents 5000, transitions [[2,"low_to_high"]], plus a mutant that treats budget<=0 as at least 1 (violates zero_budget_accounting).
  - RED: python3 - <<'EOF' ... reference.py with 'entries > max(budget, 1)' graded against cases.json -> 'budget_floor_at_1 caught: 0 []'
  - GREEN: validate_assignment.py q46 reports the new budget=0/entries=1 case failing for the max(budget,1) mutant and passing for reference/alt_correct; reference(classify)({'leg':'outright','window':2,'enter_cents':5000,'exit_cents':2500,'budget':0,'obs':[[1,100],[2,104]]})['status'] == 'budget_exceeded'

### q78 (`t_dfd61882`) — PARKED: mandatory Claude collaboration prerequisite cannot be satisfied; no authorization created; protected/review state preserved — 6 current lifecycle findings (artifact digest `d01816ea84c882fc`, ref `96d073ac21d6eb1d`)
Run count before: 5; latest first-line 2026-12-15T00:01:05 RETURN_WITH_CORRECTION (matches current: True).
- F1: Spec line 28 makes an estimate lookahead only when fit_session > decision_session or data_through_session > fit_session; a case with data_through_session < fit_session (valid, non-lookahead) is required to falsify a != check.
  - fix: Add a boundary fixture (e.g. leg outright, H=2, F=0, C=10, estimates [[1,4,2,20]], decisions [[1,5,1,10]]) with expected status value_mismatch, assigned [[1,20,'mismatch']], totals from reference.py, plus a case entry.
  - RED: python3 tools/campaign/ofeb100/tasks/q78/grader.py /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q78probes/A_data_through_lt_fit_wrong -> {"planned":112,"assertions":112,"failed":[],"verdict":"pass"}; on the proposed packet the mutant returns status lookahead/decayed 0 vs reference value_mismatch/decayed 20.
  - GREEN: Add the boundary case above; grader must reject A_data_through_lt_fit_wrong with a mismatch on that case while reference.py passes.
- F2: Spec line 28 defines contamination as data_through_session > fit_session regardless of decision_session; a case where decision_session >= data_through_session must still be lookahead.
  - fix: Add a negative/causality fixture with fit_session=4, data_through_session=7, decision_session=8 (claimed equal to undecayed/decayed as chosen) expecting status lookahead, assigned [[1,0,'lookahead']], lookahead_count 1.
  - RED: python3 tools/campaign/ofeb100/tasks/q78/grader.py /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q78probes/B_contamination_vs_decision_time -> assertions 112, failed [], verdict pass; on packet {estimates:[[1,4,7,20]],decisions:[[1,8,1,5]]} it returns status ok/decayed 5 while reference returns lookahead/0.
  - GREEN: Add that fixture and expected lookahead output; grader must reject B_contamination_vs_decision_time on it.
- F3: Spec line 28 makes an estimate unavailable when fit_session > decision_session even if data_through_session <= decision_session; a case with fit_session > decision_session and data_through_session <= decision_session must be lookahead.
  - fix: Add a negative fixture with estimates [[1,8,3,20]] and decision [[1,6,1,20]] expecting status lookahead, assigned [[1,0,'lookahead']], lookahead_count 1, claimed total 20.
  - RED: python3 tools/campaign/ofeb100/tasks/q78/grader.py /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q78probes/C_availability_data_not_fit -> assertions 112, failed [], verdict pass; on packet {estimates:[[1,8,3,20]],decisions:[[1,6,1,20]]} it returns status value_mismatch with float 40.0 while reference returns lookahead/0.
  - GREEN: Add that fixture and expected; grader must reject C_availability_data_not_fit on it (and reject the float output).
- F4: Spec lines 40 defines lookahead_count and due_count as the number of decisions with each verdict; the suite must contain a case with count 2 to falsify a boolean 0/1 count.
  - fix: Add a lookahead_count=2 fixture (estimates [[1,8,8,20],[2,9,9,20]], decisions [[1,3,1,20],[2,4,2,20]]) and a due_count=2 fixture (H=10,F=0,C=4, estimates [[1,0,0,30],[2,0,0,30]], decisions [[3,4,1,30],[4,4,2,30]]), with expected fields from reference.py.
  - RED: python3 tools/campaign/ofeb100/tasks/q78/grader.py /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q78probes/D_boolean_counts -> assertions 112, failed [], verdict pass; proposed lookahead fixture candidate returns lookahead_count 1 vs reference 2, due fixture candidate returns due_count 1 vs reference 2.
  - GREEN: Add the two fixtures and expectations; grader must reject D_boolean_counts with count mismatches of 1 vs 2.
- F5: Spec line 32 requires status invalid for any duplicate est_id and any duplicate decision_id, not only adjacent duplicates.
  - fix: Add a fixture with estimates ids 1,2,1 (or decisions ids 1,2,1) and valid otherwise, expecting status invalid with blank fields; add both est and decision variants.
  - RED: python3 tools/campaign/ofeb100/tasks/q78/grader.py /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q78probes/E_adjacent_duplicates_only -> assertions 112, failed [], verdict pass; on estimates [[1,0,0,20],[2,0,0,30],[1,2,2,10]] candidate returns status lookahead while reference returns invalid.
  - GREEN: Add the two non-adjacent duplicate fixtures expecting invalid; grader must reject E_adjacent_duplicates_only.
- F6: Spec line 32 requires invalid when ANY estimate or decision entry has est_id<=0, fit_session<0, data_through_session<0, decision_id<=0 or decision_session<0, including entries after the first row.
  - fix: Add a fixture with estimates [[1,0,0,20],[2,-1,0,30]] and one with decisions [[1,0,1,20],[2,-1,1,20]], both expecting status invalid and all-zero blank output.
  - RED: python3 tools/campaign/ofeb100/tasks/q78/grader.py /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q78probes/F_first_row_fields_only -> assertions 112, failed [], verdict pass; on those packets candidate returns status ok (est case) and lookahead (decision case) while reference returns invalid.
  - GREEN: Add both second-row-invalid fixtures expecting invalid; grader must reject F_first_row_fields_only.

## D2 — Q27 reference/grader correction

Eligible: q27; escalation `claude_joint` valid; exact CLAUDE-JOIN.md line 12 citations verified. Minimum spec-compliant correction; RED/GREEN below.

### q27 (`t_5b9ec749`) — 5 current lifecycle findings (artifact digest `7fe05615d578ef12`, ref `a5b7d9bdd5fd8f02`)
- F1: Spec requires the active order to remain the old order until REPLACE_ACK, so an old-order CANCEL_ACK leaves the old order CANCELLED when no replacement is ever acknowledged; no case exercises REPLACE_REQUEST plus old CANCEL_ACK with no REPLACE_ACK, so a candidate that activates new_order_id at REPLACE_REQUEST survives.
  - fix: Add fixture old_cancel_before_ack_no_ack.json (root O initial_qty 5; SUBMIT O; REPLACE_REQUEST O->P target 5; CANCEL_ACK O; end) and a cases.json entry expecting order_status CANCELLED, working_qty 0, filled_qty 0; add the early-active mutant to mutants/.
  - RED: Inline probe executing reference.py with active set at REPLACE_REQUEST and comparing all fixtures to grader.expected: output 'H1 existing: 0'; on the no-ack fixture oracle gives {'order_status': 'CANCELLED', 'working_qty': 0, ...} and mutant gives {'order_status': 'WORKING', 'working_qty': 5, ...}.
  - GREEN: After adding the fixture/case, grader expected for the new fixture asserts order_status=='CANCELLED' and working_qty==0, and validate_assignment.py q27 reports the early-active mutant CAUGHT while reference and alt_correct still pass.
- F2: Spec says a fill is applied regardless of whether a request or acknowledgement has appeared, and working_qty tracks unique fills on the whole chain; no case places a fill on new_order_id between REPLACE_REQUEST and REPLACE_ACK, so accepting only order IDs registered at REPLACE_ACK survives.
  - fix: Add fixture fill_new_before_replace_ack.json: SUBMIT A; FILL A e1 qty1@100; REPLACE_REQUEST A->B target 3; FILL B e2 qty1@101; REPLACE_ACK A->B; expect filled_qty 2, position 2, working_qty 1, fees 20. Add a mutant registering new_order_id only at REPLACE_ACK.
  - RED: Inline probe: 'knows_new_only_at_ack existing mismatches: 0'; with the added payload, oracle returns {'working_qty': 1, 'filled_qty': 2, 'position': 2, 'avg_entry_ticks': [201, 2], 'unrealized_pnl_cents': 1250, 'fees_cents': 20} while the mutant omits e2.
  - GREEN: New case asserts filled_qty==2, working_qty==1 and fees_cents==20; validate_assignment.py q27 reports the new mutant CAUGHT and reference/alt_correct PASS.
- F3: Spec says a fill is authoritative even after a replacement acknowledgement and the old order remains part of the chain; no case has a fill on the old order after REPLACE_ACK, so a candidate that accepts fills only for the currently active order survives.
  - fix: Add fixture old_order_fill_after_replace_ack.json (REPLACE_REQUEST A->B target 4; REPLACE_ACK A->B; FILL A e1 qty2@100) and expect filled_qty 2, working_qty 2, position 2, avg [100,1], fees 20; add the active-only fill mutant.
  - RED: Inline probe: 'active_only_fills existing mismatches: 0'; new-payload run prints oracle {'working_qty': 2, 'filled_qty': 2, 'position': 2, 'fees_cents': 20} vs mutant {'working_qty': 4, 'filled_qty': 0, 'position': 0, 'fees_cents': 0}.
  - GREEN: New case asserts filled_qty==2 and fees_cents==20; validator reports the active-only mutant CAUGHT and reference/alt_correct PASS.
- F4: Spec says duplicate exec_id is ignored before any quantity, position, fee or P&L change, independent of payload fields; every duplicate fixture repeats an identical fill payload, so a candidate deduplicating only on (exec_id, order, side, qty, price) survives.
  - fix: Add fixture duplicate_exec_id_changed_payload.json with two FILLs sharing exec_id x1 but different qty/price, expecting the second ignored (filled_qty 2, position 2, fees 50); add the content-key mutant.
  - RED: Inline probe: 'H4 existing: 0'; new-payload comparison prints oracle {'working_qty': 2, 'filled_qty': 2, 'position': 2, 'avg_entry_ticks': [100, 1], 'unrealized_pnl_cents': 2500, 'fees_cents': 50} vs mutant {'working_qty': 1, 'filled_qty': 3, 'position': 3, 'avg_entry_ticks': [301, 3], 'unrealized_pnl_cents': 2500, 'fees_cents': 75}.
  - GREEN: New case asserts filled_qty==2 and fees_cents==50; validator reports the content-key mutant CAUGHT and reference/alt_correct PASS.
- F5: Spec says a fill is applied regardless of whether a request or acknowledgement has already appeared and the task prompt says all chain order IDs are known; reference.py and grader.py instead drop a fill whose order_id has not yet been added by an earlier REPLACE_REQUEST, and no fixture tests a new-order fill before its REPLACE_REQUEST.
  - fix: Pre-populate the known set in reference.py and grader.py from all SUBMIT/REPLACE_REQUEST order IDs in the payload (or accept every FILL since chain IDs are guaranteed known), then add fixture fill_before_replace_request.json asserting the fill counts with working_qty 3, position 1, fees 10.
  - RED: Inline probe loading grader.expected and reference.py on the payload prints identical wrong output for both: {'working_qty': 4, 'filled_qty': 0, 'position': 0, 'fees_cents': 0} instead of applying the fill.
  - GREEN: After fixing the known-set construction in both reference.py and grader.py, the new fixture returns filled_qty 1, position 1, working_qty 3, fees_cents 10 and validate_assignment.py q27 passes reference, alt_correct and all mutants.

## D3 — stale-guidance recovery

All seven cards satisfy the stale-guidance condition: run 3 predates or omitted the current material first-line findings (counts below); current lifecycle findings and exact source SHA are recorded. Exception is single-use, only via `owner_stale_guidance_exception` stage plus `D3_stale_guidance_recovery` authorization; no counter reset or policy change.

### q28 (`t_0faabf1b`) — run3 2026-12-15T01:10:59 note `5 findings outstanding, worker run 3/3`; current first-line 2026-12-15T01:20:58 -> 8 findings; artifact matches=True; artifact digest `c5e4ef37ca234eb3`
- F1: Spec requires exact realised P&L when a position is closed on either side; no fixture closes a long position, so a wrong long-side sign passes every case.
  - fix: Add a fixture closing a long (initial qty 2, avg [100,1], execution SELL 2 @ 105) expecting realized_pnl_cents 12500 and avg [0,1], and register it in cases.json.
  - RED: python3 /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q28_probe.py -> 'long_realized_wrong_sign existing_suite: PASS-ALL'; 'long_close ref= 12500 buggy= -12500'
  - GREEN: With the new fixture, the same probe reports CAUGHT for long_realized_wrong_sign and assert grader.expected(fixture)['realized_pnl_cents']==12500==reference.
- F2: Spec same-side averaging uses |p| and |q|; no fixture adds to a short position, so a signed-position averaging bug passes.
  - fix: Add a short same-side fill fixture (initial qty -2 avg [100,1], SELL 1 @ 90) expecting avg [290,3], and register it.
  - RED: python3 /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q28_probe.py -> 'short_same_side_signed_pos existing_suite: PASS-ALL'; 'short_same_side ref= [290, 3] buggy= [110, 1]'
  - GREEN: With the new fixture, the probe reports CAUGHT for short_same_side_signed_pos and assert grader.expected(fixture)['avg_entry_ticks']==[290,3].
- F3: Spec position arithmetic must flip position and reset the average when an execution exceeds the open size; no fixture crosses zero, so the remainder branch is untested.
  - fix: Add crossing fixtures both directions (long->short and short->long), at minimum long 2 @100 SELL 5 @110 expecting position -3, avg [110,1], realized 25000, and register them.
  - RED: python3 /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q28_probe.py -> 'cross_zero_keeps_old_avg existing_suite: PASS-ALL'; 'cross_zero ref= (-3, [110, 1]) buggy= (-3, [100, 1])'
  - GREEN: With the crossing fixture, the probe reports CAUGHT for cross_zero_keeps_old_avg and assert grader.expected(fixture)['avg_entry_ticks']==[110,1] and ['position']==-3.
- F4: Task states an acknowledgement never changes accounting; every fixture acknowledgement repeats an already-seen execution exec_id, so routing acknowledgements through the execution branch passes.
  - fix: Add a fixture containing a valid acknowledgement with an exec_id that never appeared in an execution, asserting position/filled/working/fees/P&L and order state are unchanged.
  - RED: python3 /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q28_probe.py -> 'ack_as_execution existing_suite: PASS-ALL'; 'novel_ack ref_filled= 0 buggy raised KeyError'
  - GREEN: With the novel-ack fixture, the probe reports CAUGHT for ack_as_execution and grader.expected(fixture)==reference with filled_qty 0 and unchanged order_states.
- F5: Spec requires order_states sorted by ascending order_id; every fixture inserts order IDs in already-ascending order, so insertion-order output passes.
  - fix: Add a fixture with multiple orders declared in descending order (e.g. local_orders O2 then O1) expecting order_states [O1,O2], and register it.
  - RED: python3 /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q28_probe.py -> 'order_states_unsorted existing_suite: PASS-ALL'; 'unsorted ref= [O1, O2] buggy= [O2, O1]'
  - GREEN: With the unsorted fixture, the probe reports CAUGHT for order_states_unsorted and assert [x['order_id'] for x in grader.expected(fixture)['order_states']]==['O1','O2'].
- F6: Spec computes unrealised P&L as an exact rational using the average denominator; all non-flat endings have denominator 1, so ignoring the denominator passes.
  - fix: Add a non-flat fixture ending with denominator>1 whose exact unrealised cents are integral, e.g. initial qty 2 avg [201,2] mark 102 expecting unrealized 3750; register it.
  - RED: python3 /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q28_probe.py -> 'unrealized_ignores_denominator existing_suite: PASS-ALL'; 'fractional_avg_unreal ref= 3750 buggy= 7500'
  - GREEN: With the fractional-average fixture, the probe reports CAUGHT for unrealized_ignores_denominator and assert grader.expected(fixture)['unrealized_pnl_cents']==3750.
- F7: Spec marks a market record stale exactly when as_of-event_time exceeds market_max_age_ns; equality is tested usable but no fixture tests one unit outside (101), so an offset threshold passes.
  - fix: Add a market record at event_time as_of-max_age-1 (age 101) expecting stale_market_ignored increment and mark unchanged, and register it.
  - RED: python3 /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q28_probe.py -> 'age_threshold_max_plus_10 existing_suite: PASS-ALL'; 'age101 ref_stale= 1 buggy= 0'
  - GREEN: With the age-101 fixture, the probe reports CAUGHT for age_threshold_max_plus_10 and assert grader.expected(fixture)['stale_market_ignored']==1.
- F8: Task accepts venue snapshot states CANCELLED and FILLED and says snapshots set an order's state; no fixture uses either state, so ignoring those snapshots passes.
  - fix: Add fixtures with venue_snapshot state CANCELLED and state FILLED (including overwriting an existing WORKING order, and a snapshot-introduced FILLED/CANCELLED order) expecting the state preserved and working_qty 0, and register them.
  - RED: Inline probe replacing reference's snapshot branch to handle only WORKING/UNKNOWN: existing_suite PASS-ALL; synthetic 'ref= [{order_id: O1, state: CANCELLED, working_qty: 0}] buggy= [{order_id: O1, state: WORKING, working_qty: 3}]'
  - GREEN: With CANCELLED/FILLED fixtures, the probe reports CAUGHT and grader.expected(fixture)['order_states'][0]=={'order_id':'O1','state':'CANCELLED','working_qty':0} (and same for FILLED).

### q30 (`t_e3d53d18`) — run3 2026-12-15T01:11:00 note `2 findings outstanding, worker run 3/3`; current first-line 2026-12-15T01:21:10 -> 11 findings; artifact matches=True; artifact digest `841c4f4a156d1243`
- F1: A visible fill with leaves==0 must remove its ID from working_entry_ids; no case has a zero-leaves fill received by decision_time_ns.
  - fix: Add a case with preexisting_entry_ids=[7] and a visible fill seq 1 id 7 side 1 qty 1 leaves 0 price 100, expecting working_entry_ids=[] and cancel_entry_ids=[].
  - RED: python3 tools/campaign/ofeb100/tasks/q30/grader.py q30probe/m_leaves0 -> {"schema":"ofeb-grade/1","planned":32,"assertions":32,"failed":[],"verdict":"pass"}
  - GREEN: Reference on that input returns working_entry_ids=[]; grader on the same added case rejects m_leaves0 [7] != [].
- F2: A fill larger than opposite inventory must match all existing lots and open the remainder as a new lot in the fill direction; no fixture crosses zero.
  - fix: Add a long-to-short flip case: fill seq 1 buy 1 @100, fill seq 2 sell 2 @101, market 101, expecting position_qty=-1, avg_entry_ticks=[101,1], gross_realized_cents=1250.
  - RED: python3 tools/campaign/ofeb100/tasks/q30/grader.py q30probe/m_crosszero -> verdict pass, 32/32 assertions
  - GREEN: On the flip input reference returns position_qty=-1, avg_entry_ticks=[101,1]; m_crosszero returns position_qty=0, avg_entry_ticks=null and fails grader.
- F3: avg_entry_ticks must be the reduced rational pair; every nonflat fixture has gcd(basis,|position|)==1.
  - fix: Add a case with one fill buy 2 @100 and market 100, expecting avg_entry_ticks=[100,1], not [200,2].
  - RED: python3 tools/campaign/ofeb100/tasks/q30/grader.py q30probe/m_unreduced -> verdict pass, 32/32 assertions
  - GREEN: Reference on buy 2 @100 returns [100,1]; m_unreduced returns [200,2] and fails the added case.
- F4: stop_stress_loss_cents uses max(0, s*(mark_ticks - stress_ticks)); every fixture has positive adverse_ticks so the clamp is never exercised.
  - fix: Add a covered long case with mark 100 and stop_ticks 110, fee 7, expecting stop_stress_loss_cents=7 (clamped at zero ticks) rather than negative.
  - RED: python3 tools/campaign/ofeb100/tasks/q30/grader.py q30probe/m_noclamp -> verdict pass, 32/32 assertions
  - GREEN: Reference returns stop_stress_loss_cents=7; m_noclamp returns -11243 and fails.
- F5: Halt persists until an authoritative release in ascending seq order; only halt-before-release is tested, never release-before-halt.
  - fix: Add a case with release seq 1 recv 10 event 10 then halt seq 2 recv 20 event 20, expecting status=halted and route_entry_qty=0.
  - RED: python3 tools/campaign/ofeb100/tasks/q30/grader.py q30probe/m_release_any -> verdict pass, 32/32 assertions
  - GREEN: Reference returns status=halted; m_release_any returns status=ready and fails the case.
- F6: Market mark selection must maximize (event_time_ns, recv_time_ns, list index); no fixture has competing usable marks with different prices.
  - fix: Add a case carrying a position and usable markets (event 99 recv 80 price 101) and (event 99 recv 90 price 100), expecting mark 100 (unrealized 0) and a tie case with equal timestamps where the later list item wins.
  - RED: python3 tools/campaign/ofeb100/tasks/q30/grader.py q30probe/m_market_first -> verdict pass, 32/32 assertions
  - GREEN: On the competing-mark input reference gives gross_unrealized_cents=0; m_market_first gives 1250 and fails; on equal event/recv reference picks later item (6250), m_market_first picks first (0).
- F7: A market observation is usable only when event age is in the inclusive range 0..market_max_age_ns; the lower bound 0 is never tested with an event_time_ns greater than decision_time_ns.
  - fix: Add a case with market event_time_ns=101 recv_time_ns=90 decision_time_ns=100, expecting status=market_unknown, plus an age=0 case expecting the mark to be usable.
  - RED: python3 tools/campaign/ofeb100/tasks/q30/grader.py q30probe/m_future_market -> verdict pass, 32/32 assertions
  - GREEN: Reference returns status=market_unknown on the future-event input; m_future_market returns status=ready and fails.
- F8: Empty fills must yield position 0, avg_entry_ticks null, and zero realised/unrealised/costs/net; every fixture contains at least one fill.
  - fix: Add a clear-market case with records=[market event 100 recv 100 price 100] and no fills, expecting full flat zero accounting with avg_entry_ticks=null.
  - RED: python3 tools/campaign/ofeb100/tasks/q30/grader.py q30probe/m_empty_fills -> verdict pass, 32/32 assertions
  - GREEN: Reference returns avg_entry_ticks=null on the no-fill input; m_empty_fills returns [0,1] and fails.
- F9: The flat-with-supplied-stop branch must report covered_qty=0/uncovered_qty=0, and the nonflat-with-null-stop branch must report covered 0 and uncovered=|position|.
  - fix: Add flat-with-stop case expecting covered_qty=0, uncovered_qty=0, stop_stress_loss_cents=0; add nonflat-with-null-stop case expecting covered_qty=0, uncovered_qty=1, stop_stress_loss_cents=null.
  - RED: python3 tools/campaign/ofeb100/tasks/q30/grader.py q30probe/m_flat_stop -> verdict pass; same for q30probe/m_nonflat_nostop -> verdict pass, 32/32
  - GREEN: Reference returns covered_qty=0 on flat-with-stop (m_flat_stop gives 3) and uncovered_qty=1 on nonflat-with-null-stop (m_nonflat_nostop crashes); both fail grader.
- F10: Records of every kind with recv_time_ns > decision_time_ns must be excluded; hidden cancel_ack exclusion is never tested.
  - fix: Add a case with preexisting_entry_ids=[7], cancel_ack seq 1 id 7 recv_time_ns=101, expecting working_entry_ids=[7] and cancel_entry_ids=[] when ready.
  - RED: python3 tools/campaign/ofeb100/tasks/q30/grader.py q30probe/m_hidden_cancel -> verdict pass, 32/32 assertions
  - GREEN: Reference keeps [7]; m_hidden_cancel returns [] and fails the case.
- F11: Duplicate deliveries share a sequence and may have different receipt times; deduplication must use a copy received by decision_time_ns, not an invisible first copy.
  - fix: Add a duplicate seq 1 fill with copy A recv 101 invisible and copy B recv 20 visible (identical business fields), expecting the fill to be applied (position_qty=1).
  - RED: python3 tools/campaign/ofeb100/tasks/q30/grader.py q30probe/m_dup_shadow -> verdict pass, 32/32 assertions
  - GREEN: Reference applies the visible copy (position_qty=1); m_dup_shadow drops it (position_qty=0) and fails.

### q39 (`t_34efddba`) — run3 2026-12-15T01:11:04 note `5 findings outstanding, worker run 3/3`; current first-line 2026-12-15T01:25:55 -> 4 findings; artifact matches=True; artifact digest `ab34e7a8423d66c6`
- F1: A recorded run whose stated expected_action is HOLD and whose observed_action differs must return DIVERGENCE_FOUND with that witness (spec lines 12-18).
  - fix: Add fixtures/mismatch_expected_hold.json: rules [{min:-2,max:5,expected_action:HOLD}], default_action NONE, self_tests_passed 1, observed_runs [{input_ticks:2, observed_action:ENTER_LONG}]; add expected DIVERGENCE_FOUND witness 2 expected HOLD observed ENTER_LONG to grader.py EXPECTED and a positive case to cases.json.
  - RED: python3 tools/campaign/ofeb100/tasks/q39/grader.py <workdir with m_hold_skip> -> {"planned": 16, "assertions": 16, "failed": [], "verdict": "pass"}; direct call on that payload returns NO_DIVERGENCE/NO_WITNESS_NO_FAULT while reference.py returns DIVERGENCE_FOUND expected HOLD observed ENTER_LONG at witness 2.
  - GREEN: After adding mismatch_expected_hold.json, python3 tools/campaign/ofeb100/tasks/q39/grader.py <m_hold_skip workdir> returns verdict "reject" failure "mismatch" with ["mismatch_expected_hold", 1] in failed; reference.py and alt_correct.py still return verdict "pass".
- F2: A recorded run outside every rule whose expected_action is default_action=NONE and whose observed_action is non-NONE must report a divergence with that witness (spec lines 12-18).
  - fix: Add fixtures/mismatch_default_none.json: rules [{min:0,max:5,expected_action:HOLD}], default_action NONE, self_tests_passed 1, observed_runs [{input_ticks:9, observed_action:HOLD}]; expected DIVERGENCE_FOUND witness 9 expected NONE observed HOLD; register in grader.py EXPECTED and cases.json.
  - RED: python3 tools/campaign/ofeb100/tasks/q39/grader.py <m_none_skip workdir> -> {"planned": 16, "assertions": 16, "failed": [], "verdict": "pass"}; reference.py on that payload returns DIVERGENCE_FOUND witness 9 expected NONE observed HOLD while m_none_skip returns NO_DIVERGENCE.
  - GREEN: After adding the fixture, grader run on m_none_skip returns verdict "reject" failure "mismatch" listing mismatch_default_none; reference.py passes.
- F3: self_tests_passed is context only and never a witness or override; a real observed mismatch must still be reported whatever its value (spec lines 14-16, 23-24; task.json prompt).
  - fix: Add fixtures/mismatch_marker_zero.json: rules [{min:0,max:5,expected_action:ENTER_LONG}], default_action NONE, self_tests_passed 0, observed_runs [{input_ticks:2, observed_action:HOLD}]; expected DIVERGENCE_FOUND witness 2 expected ENTER_LONG observed HOLD; register in grader.py EXPECTED and cases.json. Also add a risk-kind case naming failsafe_on_stale_or_unknown and deterministic_limits.
  - RED: python3 tools/campaign/ofeb100/tasks/q39/grader.py <m_zero_suppress workdir> -> {"planned": 16, "assertions": 16, "failed": [], "verdict": "pass"}; reference.py on that payload reports the witness 2 divergence while m_zero_suppress returns NO_DIVERGENCE.
  - GREEN: After adding mismatch_marker_zero.json, grader on m_zero_suppress returns verdict "reject" failure "mismatch" listing mismatch_marker_zero; reference.py and alt_correct.py pass.
- F4: Rules are evaluated in the given list order; the first matching rule wins, even when a later rule overlaps and has a smaller min_input_ticks (spec lines 12-13).
  - fix: Add fixtures/unsorted_overlapping_rules.json: rules [{min:0,max:10,expected_action:ENTER_LONG},{min:-5,max:5,expected_action:HOLD}], default_action NONE, self_tests_passed 1, observed_runs [{input_ticks:0, observed_action:HOLD}]; expected DIVERGENCE_FOUND witness 0 expected ENTER_LONG observed HOLD; register in grader.py EXPECTED and cases.json.
  - RED: python3 tools/campaign/ofeb100/tasks/q39/grader.py <m_sort_min workdir> -> {"planned": 16, "assertions": 16, "failed": [], "verdict": "pass"}; direct call: reference.py on that payload returns DIVERGENCE_FOUND witness 0 expected ENTER_LONG observed HOLD, m_sort_min returns NO_DIVERGENCE.
  - GREEN: After adding unsorted_overlapping_rules.json, grader on m_sort_min returns verdict "reject" failure "mismatch" listing unsorted_overlapping_rules; reference.py passes.

### q48 (`t_f521e2ca`) — run3 2026-12-15T01:21:20 note `1 findings outstanding, worker run 3/3`; current first-line 2026-12-14T22:20:55 -> 6 findings; artifact matches=True; artifact digest `1d36e1f88ab710c5`
- F1: Rule 1 invalid status must precede rule 2 unknown when an invalid field coincides with no quote at or before decision_ts; no fixture combines an invalid field with an empty/future-only quote list.
  - fix: Add a fixture (e.g. fixtures/invalid_side_unknown_quotes.json) with side='hold' and quotes only after decision_ts, expected status 'invalid' with all numeric fields 0; register it in cases.json.
  - RED: python3 /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q48_probe2.py -> unknown_before_invalid: verdict=pass failure=None failed_count=0
  - GREEN: Re-run the same probe: unknown_before_invalid: verdict=reject failure=mismatch failed_count>=2, and python3 tools/campaign/ofeb100/validate_assignment.py q48 still reports VALIDATED.
- F2: Rule 1 invalid status must precede rule 3 stale when an invalid side/qty/baseline/instrument coincides with a stale causal quote; no fixture combines an invalid field other than max_age with a stale causal quote.
  - fix: Add a fixture (e.g. fixtures/invalid_baseline_stale_quote.json) with baseline_spread_ticks=0 and a causal quote older than max_age, expected status 'invalid' with numeric fields 0; register it in cases.json.
  - RED: python3 /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q48_probe2.py -> stale_before_side_validity: verdict=pass failure=None failed_count=0
  - GREEN: Re-run the same probe: stale_before_side_validity: verdict=reject failure=mismatch failed_count>=2; validate_assignment.py q48 still VALIDATED.
- F3: Rule 1 rejects qty <= 0, but only qty = 0 is exercised; qty < 0 is never tested, so a qty == 0 check is accepted.
  - fix: Add fixtures/invalid_qty_negative.json with qty=-1 (expected invalid, numeric fields 0) and register it in cases.json, or change invalid_qty to qty=-1 and keep a separate qty=0 case.
  - RED: python3 /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q48_probe.py -> qty_eq_zero: verdict=pass failure=None failed_count=0
  - GREEN: Re-run q48_probe.py: qty_eq_zero: verdict=reject failure=mismatch failed_count>=2; validate_assignment.py q48 still VALIDATED.
- F4: Rule 1 rejects baseline_spread_ticks <= 0, but only baseline = 0 is exercised; baseline < 0 is never tested, so a baseline == 0 check is accepted.
  - fix: Add fixtures/invalid_baseline_negative.json with baseline_spread_ticks=-1 (expected invalid, numeric fields 0) and register it in cases.json.
  - RED: python3 /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q48_probe.py -> baseline_eq_zero: verdict=pass failure=None failed_count=0
  - GREEN: Re-run q48_probe.py: baseline_eq_zero: verdict=reject failure=mismatch failed_count>=2; validate_assignment.py q48 still VALIDATED.
- F5: Rule 4 says forward_spread_ticks is a signed calendar-spread change and the favourable move is negated for a sell, but no fixture has a negative forward_spread_ticks or a favourable calendar sell, so an abs() on the calendar move passes.
  - fix: Add two fixtures: calendar buy with forward_spread_ticks=-20 (expected Gross = qty*(-20)*250) and calendar sell with forward_spread_ticks=-3 (expected Gross = qty*(+3)*250), both registered in cases.json.
  - RED: python3 /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q48_probe.py -> calendar_abs_move: verdict=pass failure=None failed_count=0
  - GREEN: Re-run q48_probe.py: calendar_abs_move: verdict=reject failure=mismatch failed_count>=2; the two new fixtures also make a sell-sign mutant fail.
- F6: Spec rule 1 lists only qty <= 0 as the qty invalidity, while reference.py additionally rejects non-int qty with a type check that is applied to no other numeric field; no case distinguishes these, so the spec and reference disagree on a branch.
  - fix: Either remove the type(qty) is not int clause from reference.py so reference matches spec rule 1, or state the integer-type requirement in rule 1 and add a matching case; apply any type rule consistently to all numeric fields.
  - RED: python3 /home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/q48_probe.py -> omit_qty_type: verdict=pass failure=None failed_count=0
  - GREEN: After aligning spec and reference, python3 tools/campaign/ofeb100/validate_assignment.py q48 prints VALIDATED and grep shows reference.py contains no type check absent from spec rule 1 (or spec lists it explicitly with a case).

### q49 (`t_f2999838`) — run3 2026-12-15T01:11:10 note `1 findings outstanding, worker run 3/3`; current first-line 2026-12-15T01:25:56 -> 4 findings; artifact matches=True; artifact digest `68f47d4dc4953bb4`
- F1: Rule 3 measures age as decision_time_ns - event_time_ns, but every stale and age-boundary case has recv_time_ns == decision_time_ns, so computing age from recv_time_ns - event_time_ns passes every case.
  - fix: Add two fixtures/cases: (a) event_time_ns=75, recv_time_ns=76, decision_time_ns=100, auction_time_ns=110, max_age_ns=20, complete, matching session/phase, min_tick=max_tick=0, reference_half_ticks=0, market 4/4 -> expected status 'stale' (recv-event=1, decision-event=25); (b) event_time_ns=80, recv_time_ns=70, decision_time_ns=100, auction_time_ns=110, max_age_ns=20, same book -> expected status 'ok' (age exactly 20 usable). Add both to fixtures/auction_requests.json and fixtures/scenarios.json and cases.json.
  - RED: python3 -c "import sys,json,tempfile,pathlib;sys.path.insert(0,'tools/campaign/ofeb100');from protocol import check;d=pathlib.Path('tools/campaign/ofeb100/tasks/q49');t=json.load(open(d/'task.json'));s=open(d/'reference.py').read().replace('when - book[\"event_time_ns\"]','book[\"recv_time_ns\"] - book[\"event_time_ns\"]');w=tempfile.mkdtemp();pathlib.Path(w,'model_output.txt').write_text('```python\n'+s+'\n```\n');r=check(d,t,w);print(r['verdict'],r['assertions'],r['failed'])" -> pass 52 []
  - GREEN: After adding the cases, the same probe prints `reject 52 [['age_stale_despite_recent_receipt', 1], ['age_stale_despite_recent_receipt', 2]]`; an added mutant mutants/m7_age_from_receipt.py makes validate_assignment.py q49 report MUTANT m7_age_from_receipt CAUGHT and VALIDATED.
- F2: Rule 3 tests quality only on the selected greatest snapshot and rule 2 says every snapshot is a full replacement, but no case has a newer complete snapshot superseding an older incomplete one, so returning incomplete whenever any visible snapshot is incomplete passes every case.
  - fix: Add fixture/case: two matching snapshots, older quality 'incomplete' at event_time_ns=90, rev=0, recv=90; newer quality 'complete' at event_time_ns=98, rev=1, recv=98 with market 4/4; decision_time_ns=100, auction_time_ns=110, max_age_ns=20, min_tick=max_tick=0, reference_half_ticks=0 -> expected {'status':'ok','price_tick':0,'matched_lots':4,'imbalance_lots':0}. Add to both fixture JSONs and cases.json.
  - RED: python3 -c "import sys,json,tempfile,pathlib;sys.path.insert(0,'tools/campaign/ofeb100');from protocol import check;d=pathlib.Path('tools/campaign/ofeb100/tasks/q49');t=json.load(open(d/'task.json'));s=open(d/'reference.py').read().replace('if book[\"quality\"] == \"incomplete\":','if any(s[\"quality\"] == \"incomplete\" for s in visible):');w=tempfile.mkdtemp();pathlib.Path(w,'model_output.txt').write_text('```python\n'+s+'\n```\n');r=check(d,t,w);print(r['verdict'],r['assertions'],r['failed'])" -> pass 52 []
  - GREEN: After adding the case, that probe prints `reject 52 [['newer_complete_replaces_older_incomplete', 1], ['newer_complete_replaces_older_incomplete', 2]]`; mutant mutants/m8_any_incomplete.py is CAUGHT by validate_assignment.py q49 and the task remains VALIDATED.
- F3: Rule ordering makes auction_closed precede stale, but no case has decision_time_ns >= auction_time_ns together with a visible stale snapshot, so a stale check placed before the closed check passes every case.
  - fix: Add fixture/case: decision_time_ns=100, auction_time_ns=100, one matching complete snapshot event_time_ns=70, recv_time_ns=80, rev=0, max_age_ns=20, min_tick=max_tick=0, reference_half_ticks=0, market 4/4 -> expected {'status':'auction_closed','price_tick':None,'matched_lots':None,'imbalance_lots':None}. Add to both fixture JSONs and cases.json.
  - RED: python3 -c "import sys,json,tempfile,pathlib;sys.path.insert(0,'tools/campaign/ofeb100');from protocol import check;d=pathlib.Path('tools/campaign/ofeb100/tasks/q49');t=json.load(open(d/'task.json'));s=open(d/'reference.py').read().replace('    if when >= request[\"auction_time_ns\"]:\n        return result\n\n    visible','    visible').replace('    if not visible:\n        return dict(result, status=\"missing\")\n\n    book = max(visible, key=lambda snapshot: (snapshot[\"event_time_ns\"], snapshot[\"revision\"]))\n    if when - book[\"event_time_ns\"] > request[\"max_age_ns\"]:\n        return dict(result, status=\"stale\")','    if not visible:\n        return dict(result, status=\"auction_closed\" if when >= request[\"auction_time_ns\"] else \"missing\")\n\n    book = max(visible, key=lambda snapshot: (snapshot[\"event_time_ns\"], snapshot[\"revision\"]))\n    if when - book[\"event_time_ns\"] > request[\"max_age_ns\"]:\n        return dict(result, status=\"stale\")\n    if when >= request[\"auction_time_ns\"]:\n        return result');w=tempfile.mkdtemp();pathlib.Path(w,'model_output.txt').write_text('```python\n'+s+'\n```\n');r=check(d,t,w);print(r['verdict'],r['assertions'],r['failed'])" -> pass 52 []
  - GREEN: After adding the case, that probe prints `reject 52 [['closed_over_visible_stale', 1], ['closed_over_visible_stale', 2]]`; mutant mutants/m9_stale_before_closed.py is CAUGHT and validate_assignment.py q49 stays VALIDATED.
- F4: The audited no-register-row disclosure is present in spec.md but the delivered task.json prompt omits Provenance entirely, so candidates graded on the contract never receive the disclosure.
  - fix: Regenerate the task.json `prompt` field from spec.md so it carries the Provenance section including the no-register-row sentence (and the Boundaries section), then rerun validate_assignment.py q49 so RECEIPT.md hashes update.
  - RED: python3 -c "import json;p=json.load(open('tools/campaign/ofeb100/tasks/q49/task.json'))['prompt'];print('Provenance' in p,'register' in p.lower())" -> False False
  - GREEN: Same command prints `True True`, and `grep -c 'There is no Q49 register row' tools/campaign/ofeb100/tasks/q49/task.json` returns 1 with validate_assignment.py q49 VALIDATED.

### q87 (`t_58a040ed`) — run3 2026-12-15T01:16:11 note `1 findings outstanding, worker run 3/3`; current first-line 2026-12-15T01:30:55 -> 3 findings; artifact matches=True; artifact digest `e4e219c6af0e2ade`
- F1: Spec line 28 requires every JSON boolean in an integer position to return invalid, but booleans are tested only for event net, baseline net, and min_sessions, so boolean event_id/session/direction/bucket, min_events, and baseline session/direction/bucket are unenforced.
  - fix: Add boolean fixtures for each remaining integer field, at minimum min_events=True, event session=True, event bucket=False/True, event_id=True, baseline session=True, baseline direction=True and baseline bucket=True, each with expected status invalid; add a mutant that uses isinstance only on those branches so the validator must catch it.
  - RED: python3 tools/campaign/ofeb100/tasks/q87/grader.py <candA workdir> -> {"verdict":"pass","assertions":102}; direct probe candA.decide(packet with min_events=True) -> 'persists' vs reference -> 'invalid'.
  - GREEN: After adding invalid_min_events_boolean.json and invalid_event_session_boolean.json (expected status invalid) and a bool-on-key-branches mutant, python3 tools/campaign/ofeb100/validate_assignment.py q87 reports the new mutant CAUGHT and candA fails with verdict reject/mismatch.
- F2: Spec line 18 requires invalid when any required key is omitted, including min_events and min_sessions, but only omission of baselines is tested.
  - fix: Add separate fixtures omitting min_events and omitting min_sessions (and one omitting events) from an otherwise valid packet, all with expected status invalid and all-zero integer fields; add a mutant that defaults missing floors to 1 and confirm the validator catches it.
  - RED: python3 tools/campaign/ofeb100/tasks/q87/grader.py <candB2 workdir> -> {"verdict":"pass","assertions":102}; direct probe with min_events or min_sessions omitted: candB2 -> 'persists' vs reference -> 'invalid'.
  - GREEN: With invalid_missing_min_events.json, invalid_missing_min_sessions.json and invalid_missing_events.json (expected invalid) plus a default-floor mutant, python3 tools/campaign/ofeb100/validate_assignment.py q87 catches the mutant and candB2 rejects with mismatch.
- F3: Spec lines 17/37 and rule order require invalid to precede thin when both hold, but no executed case combines thin counts with a malformed/invalid baseline or event in a non-empty packet.
  - fix: Add at least one interaction fixture (for example 30 events with min_events=31 plus a duplicate baseline key, and one with thin counts plus an invalid baseline type) with expected status invalid; add a mutant deferring duplicate-baseline validation past the floor check so the validator proves the case is sensitive.
  - RED: python3 tools/campaign/ofeb100/tasks/q87/grader.py <candD workdir> -> {"verdict":"pass","assertions":102}; direct probe thin+duplicate baseline: candD -> 'thin' vs reference -> 'invalid'.
  - GREEN: After adding interaction_invalid_beats_thin.json (expected invalid) and a deferred-duplicate-check mutant, python3 tools/campaign/ofeb100/validate_assignment.py q87 reports the mutant CAUGHT and candD rejects with mismatch.

### q91 (`t_96d1f475`) — run3 2026-12-15T01:16:14 note `1 findings outstanding, worker run 3/3`; current first-line 2026-12-15T01:30:56 -> 4 findings; artifact matches=True; artifact digest `a3ce684823512e82`
- F1: Rule 8 precedence: zero_naive must outrank sign_flipped, but no case has authoritative_flow_cents > 0 and naive_flow_cents == 0, so moving the zero_naive test after sign_flipped passes the whole suite.
  - fix: Add a fixture with authoritative_flow_cents > 0 and naive_flow_cents == 0 and expected reason "zero_naive" (e.g. outright, materiality_cents 0, records [[1,0,"buy",10,4,10],[1,1,"buy",1,4,20],[2,0,"sell",11,4,30],[2,1,"sell",12,4,40],[3,0,"buy",12,4,50]] -> naive 55000-115000+60000=0, authoritative 5000-60000+60000=5000, reason zero_naive), and register it in cases.json.
  - RED: python3 probe: take reference.py, swap the `elif naive_flow == 0` block after `elif (auth_flow > 0) != (naive_flow > 0)`, wrap in ```python``` as model_output.txt, call ofeb_harness.grade(task, workdir, None, 'assess', mode='repeat'). Actual output: `signflip_before_zero_naive pass 0 []` (0 mismatches; whole suite passes).
  - GREEN: After adding the positive-auth zero-naive fixture, rerun the same probe: grade must return verdict=reject with failed cases including the new case, while validator reports reference PASS and mutant CAUGHT.
- F2: Rule 8 sign_flipped: signs differ is symmetric, but the suite only covers authoritative < 0 with naive > 0; a mutant that checks only `auth_flow < 0 and naive_flow > 0` passes every case.
  - fix: Add a fixture with positive authoritative flow and negative naive flow, e.g. outright, materiality_cents 0, records [[1,0,"sell",3,4,10],[1,1,"buy",1,4,20]] -> naive -15000+5000=-10000, authoritative 5000, delta 20000, expected reason "sign_flipped", flow_sign 1, observation_count 1, correction_count 1, material_correction_count 1, total_correction_delta_cents 20000.
  - RED: python3 probe replacing the sign_flipped branch with `elif auth_flow < 0 and naive_flow > 0:` and running ofeb_harness.grade on all fixtures. Actual output: `asym_signflip pass 0 []`.
  - GREEN: With the new positive-auth/negative-naive fixture, the same mutant must fail that case (grade verdict=reject, >=1 mismatch); reference.py must still pass all cases.
- F3: Rule 1 and line 39 state true/false are not integers for every integer field, yet cases only test bool for qty and id; accepting bool for as_of, materiality_cents, rev, price_tick or observed_at (and non-integer float rev) passes the suite.
  - fix: Add negative fixtures invalid_as_of_bool, invalid_materiality_bool, invalid_rev_bool, invalid_price_bool_outright, invalid_observed_bool and invalid_rev_float, each expecting the all-zero invalid dict, and register them in cases.json.
  - RED: python3 probe applying `isinstance` to the rev/price_tick/observed_at/as_of/materiality check one at a time and running ofeb_harness.grade. Actual output: `bool_rev pass None failed cases: 0 []`, `bool_price pass None failed cases: 0 []`, `bool_observed pass None failed cases: 0 []`, `bool_asof pass None failed cases: 0 []`, `bool_mat pass None failed cases: 0 []`, `float_rev pass None failed cases: 0 []`.
  - GREEN: After adding those fixtures, each single-field bool/float-rev mutant must be rejected by the new fixture(s) while reference.py still passes all cases and the validator reports each new mutant CAUGHT.
- F4: Rule 3 with rule 5: duplicate retransmissions of an unchanged payload collapse to one observation even when rev is null; no case has multiple same-id rows with identical payload and rev null, so returning ambiguous_no_revision_marker for that id passes.
  - fix: Add fixture e.g. outright, as_of 100, materiality_cents 100, records [[9,null,"buy",1,4,10],[9,null,"buy",1,4,20]] expecting reconciled, reason sign_preserved, observation_count 1, correction_count 0, material_correction_count 0, authoritative_flow_cents 5000, naive_flow_cents 10000, total_correction_delta_cents 0, flow_sign 1.
  - RED: python3 probe adding the null-rev multi-row short-circuit in the single-payload branch and running ofeb_harness.grade. Actual output: `dup_null_rev_changed_behavior pass 0 []`.
  - GREEN: With the new fixture, the probe must fail it (grade verdict=reject, mismatch on the new case) while reference.py passes all cases.

## Acceptance controls

All worker edits verified by deterministic CPU `validate_assignment.py` and `ofeb-receipt.py`; fresh DeepSeek Flash first-line review bound to exact artifact hash; independent acceptance unchanged; risk-critical cards retain risk-specific review requirements. Where mandatory reviewers unavailable, evidence is retained and only the acceptance dependency parked.
