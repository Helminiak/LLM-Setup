# OFEB-100 continuation

The campaign stopped overnight on 2026-12-12 because nothing outside the conversation was ever
scheduled to resume it. A session that ends takes its loop with it; the quota reset at 02:08 and
03:10 passed with no worker to notice. That is a missing mechanism, not a missing instruction, and
this file records the mechanism that replaces it.

## Scheduler identity

    job       f80d0d6b7c4e
    name      OFEB-100 campaign watchdog (zero-model)
    schedule  */5 * * * *
    mode      no-agent (script stdout delivered directly, no model turn)
    script    ~/.hermes/profiles/hermes-supervisor/scripts/ofeb100_watchdog.py
    host      the running Hermes gateway, profile hermes-supervisor
    workdir   /home/joe/LLM-Setup

A tick costs no model tokens. It reads state, decides, and exits. Tokens are spent only when it
actually launches a worker, which is the only case where tokens buy anything.

## State

    /home/joe/.local/state/ofeb100/state.json   active workers, quota blocks, last tick, counters
    /home/joe/.local/state/ofeb100/events.jsonl one line per tick and per transition
    /home/joe/.local/state/ofeb100/logs/        stdout of every dispatched run
    /home/joe/.local/state/ofeb100/packets/     the isolated packet each worker was given
    /home/joe/.local/state/ofeb100/STOP         owner stop flag — no dispatch at all
    /home/joe/.local/state/ofeb100/PAUSE        owner pause flag — no dispatch, state kept

The owner stops the campaign with `touch …/STOP` and resumes it by removing the file. Nothing else
can stop it: quota exhaustion, a blocked assignment, a finished stage and a context compression are
all recorded as states, not as endings.

## What a tick decides

    owner STOP or PAUSE present          no action, state preserved
    a dispatched run is still alive      leave it alone; a long run is not a failure
    a run finished                       record it; parse its log for a provider usage limit
    a host is quota-blocked              skip that host until the stated reset
    an authorised host is idle and a    prepare an isolated packet, launch one batch, record the
      batch is pending                   pid and log so the next tick cannot repeat it

Duplicate prevention is by process identity on the process's own host, not by elapsed time and not
by assumption. Batch selection subtracts both what the manifest already records and what any live
worker was given, so a tick that runs while a worker is mid-flight cannot hand out the same pair.

## Verified behaviour

    1. idle campaign, no active worker        would dispatch q41/q42 to an idle host
    2. live worker injected on 5090fe         waiting_workers; next batch advanced to q43/q44
    3. MacBook Air quota set in the future    excluded from idle hosts
    4. same quota moved into the past         host becomes idle and eligible again
    5. STOP flag present                      no action, decision recorded as owner_stop
    6. real dispatch                          q41/q42 launched, pid alive, packet and log written

Test 4 is the one that failed overnight in the only way that matters: capacity returned and nothing
was there to use it. The watchdog now treats a quota reset as a timestamp to wait for, not as a
reason to stop.

## Three faults found while proving remote dispatch

The first remote dispatch reported a pid and did nothing. Each fault was silent, and each would
have looked identical to a healthy run in the state file:

    1. local paths on a remote host   the log was opened at /home/joe/..., which does not exist on
                                      macOS, so the shell died before codex started. The packet is
                                      now shipped with tar+scp and the log written under /tmp.
    2. setsid is not on macOS         the launch line was Linux-only. Replaced with nohup and a
                                      detached subshell, which both platforms have.
    3. archive extracted one level    tar wrote packets/<name>/ while the launcher expected
       too high                       packets/<name>; corrected the extraction target.

The general lesson is the same one that has recurred all campaign: a dispatch that reports success
is not a dispatch that ran. The state file now records the pid, the remote packet path, the remote
log path and any launch error, and a run whose log never appeared is reaped as `dispatch_failed`
rather than counted as progress.

## Limits, stated plainly

It dispatches work; it does not accept it. A finished task is recorded as finished with its log, and
the orchestrator still imports it, runs the canonical validator from the repository, and decides.
Auto-acceptance would reintroduce exactly the failure this campaign spent a day correcting, where a
green validator signed off code that opened a short against a breached risk limit.

It runs one batch per host at a time. It does not rebalance a batch between hosts, alter
`model_reasoning_effort`, or touch the production lanes, the guards or the 48-hour observation.

## False-running cards — the mechanism, and the sweep (2026-12-14)

Forty-five cards were found in `running` with no process, no run record and no delivered
artefact. The cause is structural, not a one-off: the bridge posted a `heartbeat` when it
launched a *review* audit, and a heartbeat moves the card to `running`. When the audit
finished, the reap path tried `request-changes` against a card that was no longer in `review`,
and the card stayed `running` forever — invisible to every query that asks for `ready` or
`review`, and unreapable because the run records had been lost.

Two changes, both small:

1. A review launch now leaves a **comment**, not a heartbeat, so the card stays in `review`
   where its own lifecycle can act on it.
2. `sweep_orphans()` runs at the start of every tick and reclaims a card that says `running`
   with no run record, no worker pid, and a start older than ten minutes. A claim is only
   evidence while a process is alive.

It is deliberately conservative: a card being claimed right now has a run record or a fresh
`started_at`, so the sweep cannot take work away from a live worker.


## A review that cannot publish its verdict (2026-12-14)

The second acceptance lane runs the Codex CLI read-only so it cannot modify a task. That also meant
it could not write its verdict file, and every Codex audit ended as `outcome=unclear` after printing
a complete, correct audit — `NOT PUBLISHED — local write approval failed`. Half the acceptance
capacity was being spent and discarded.

The reviewer's sandbox is not the thing to loosen. The verdict is a fact about the audit whether it
reaches disk or stdout, so the reap path now parses the last well-formed `{"verdict": ...}` object
out of the reviewer's own log when the file is absent, and only accepts the four verdict words. A
log with no such object still yields nothing, so a failed review cannot be mistaken for a verdict.

## Two dispatch faults found at 11:18 (2026-12-14)

1. **Re-authoring work that exists.** A reworked card passes through `ready` for a moment when its
   gate is released, and the authoring lane took two of them (q05, q06) and started Codex on tasks
   that were already corrected and in review. The packet is a copy, so the repository was never at
   risk, but the frontier turns were wasted. `ready_cards()` is now filtered by `mechanical_ok`, so
   a card carrying a fresh PASS receipt is never dispatched for authoring again.
2. **A host that cannot be reached killed the tick.** `ship()` raises on scp/ssh failure, and the
   raise escaped `main()` — losing the run records for every card not yet reaped, which is the same
   stranding failure as before. A dispatch failure now comments `outcome=dispatch_failed` with the
   reason, reclaims the card, and the tick continues with the remaining hosts.

## State at 11:35 ET, 2026-12-14 — what a successor needs

**Authoring is done**: 99 of 100 task directories exist and `validate_assignment.py` passes on every
one of them. q51 is the single gap and it is a real incompatibility, not neglect: its entry takes two
positional arguments while `ofeb-grade/1` calls `fn(payload)`, and expressing it would change frozen
content.

**Accepted: 20** (q01 q05 q07 q08 q09 q10 q11 q12 q13 q16 q23 q43 q45 q47 q53 q57 q59 q61 q63 q75
q77 — with q12 and q13 having gone through the full reject/rework/re-audit cycle). Everything else is
in review or rework.

**The one number that matters**: mechanical validation is *not* acceptance, and it never was. Every
authored task that has been independently audited so far has been rejected on first audit — 7 of 7
(q83, q93, q94, q97, q98, q99, q100) — and the reason is never arithmetic. It is always a rule that
no case can falsify. Four shapes, written up in `ACCEPTANCE-STANDARD.md`: a precedence pair where
neither side is ever alone, missing sign/short/zero-crossing coverage, a per-branch check tested on
one branch, and a citation that outruns its register row. The other 17 authored tasks (q80-q92, q95,
q96) have not been audited yet, so their first-audit result is unknown rather than assumed good.

**Requirement for every corrective dispatch**: the worker must write the violating implementation,
run the grader against it, and paste `before: 0/N` and `after: k/M`. Correctives that returned a list
without counts produced tasks that were rejected again; correctives that returned counts (q83, q93,
q94, q97-q100) closed on the first pass.

**Acceptance throughput**: two lanes on the 5-minute bridge tick, roughly 24 audits/hour combined.
The Codex lane runs read-only and cannot write its verdict file; the reap path parses the verdict out
of its log. Do not "fix" that by loosening the sandbox.

**Known live faults in the bridge, both fixed this session**: it will no longer re-author a card that
carries a fresh mechanical PASS (a reworked card passes through `ready` for a moment and was being
claimed twice), and a dispatch to an unreachable host now comments `dispatch_failed`, reclaims the
card and continues instead of killing the tick.

## When one acceptance lane hits its provider wall (2026-12-14 11:37)

The Claude lane printed `You've hit your 5-hour limit · resets 2:20pm` and two defects surfaced that
only appear in that situation.

1. **The failover did not fail over.** The review queue and the lane's availability were the same
   expression, so marking Claude quota-blocked emptied the queue and the Codex reviewer loop below it
   never ran. A provider wall stopped all acceptance instead of moving it to the other lane. The queue
   is now computed independently and the lane is chosen after.
2. **A silent run inherited the previous verdict.** The verdict path is per card, not per run, so a
   review that produced nothing - exactly what a quota wall produces - loaded the verdict file left by
   the previous audit and failed the card on evidence about a version of itself that no longer exists.
   This wrongly rejected q21 minutes after it had been correctly corrected, and the authoring lane
   then dispatched it for re-authoring. Verdicts are now only accepted if they were written during the
   run (`verdict_is_fresh`), with a positive and a negative control.

Both are the same class of fault as the rest of this campaign's infrastructure problems: a signal that
describes one situation being read as a signal that describes another.

**Quota state**: Claude is blocked until 14:20 local and the block expires by itself. Codex remains
available and is now the only acceptance lane. Do not substitute a metered API or a paid fallback to
create capacity; the queue can wait for the subscription to reset.

## Owner directive 14:15 ET — acceptance efficiency, not authoring throughput

Scope: authoring is complete at 99/100 and is no longer the constraint. The constraint is the
independent audit pass rate, measured at 10% over the 4h window (50 audits, 5 SOUND, 15 accepted,
3.3 audits per acceptance).

Changed at the owner's instruction:
- **The bridge's authoring lane is off.** `cards` is empty unless `OFEB_AUTHORING` is set. Routine
  corrective engineering is dispatched by the supervisor to DeepSeek Flash 1214; Codex and Claude do
  independent acceptance and substantive escalation only. Driving both sides of a card from the same
  frontier pool is what produced q83's third rejection at frontier expense.
- **No card is re-audited unchanged.** `corrected_since_rejection()` compares the mechanical receipt
  against the newest DEFECTIVE verdict and only releases a card once the work has actually changed.
  Previously a rejection put the card back in front of a reviewer with nothing repaired between the
  two passes - a paid retry of a known result.
- **Measurement**: `~/.hermes/profiles/hermes-supervisor/scripts/ofeb-metrics.py` reports rolling
  acceptance rate, repeated-rejection rate, audits per acceptance and accepts per hour from the board
  and the audit comments. Baseline at 14:13: 10.0% acceptance (5/50), 6.8% of audited tasks rejected
  more than once, 4.90 accepted/hour, 3.3 audits per acceptance.

Local GPUs: both lanes answer health (GPU0 :19297 behind :19097, GPU1 :18999 behind :19098) and are
used per ROUTING-CAPABILITY.json where a capability was measured. The current correction class is
executed-probe falsification, which no local lane has demonstrated, so it goes to the DeepSeek workers.

## 14:30 ET — the review column is now evidence-backed, and six cards are parked

The receipt sweep ran over every never-rejected task and produced 35 PASS receipts from the real
validator, plus one correct refusal: q51, whose entry takes two positional arguments and cannot be
expressed in `ofeb-grade/1`. That is the same incompatibility the card has carried all along, so the
sweep agreeing with it is a check on the sweep.

State of the review column: 68 cards, **43 admissible** on current evidence, 25 with genuine
outstanding findings. None of the 25 is merely missing a receipt — every one has an audit finding that
has not been closed. Seventeen of them are within the corrective limit and were dispatched to the
DeepSeek lane in five batches (q02, q15, q18, q20, q22, q25, q26, q27, q29, q31, q32, q34, q35, q36,
q37, q38, q40); q83 and q85 are already in flight.

Six are parked rather than cycled: **q01 (15 rejections), q05 (15), q14 (9), q06 (6), q17 (4), q21
(4)**. They are past the corrective limit and each has an unclosed finding. The SOP says escalate, not
cycle, so they are held for substantive escalation with their escalation bases recorded; another
routine DeepSeek pass would be the same experiment a sixteenth time.

Acceptance is now gated on evidence rather than on inspection, and the two things that were silently
wrong are fixed: unchanged artifacts are not re-reviewed, and a silent run cannot inherit the previous
verdict.

## 14:35 ET — Codex lane exhausted, and q41 reaches the end of its rope

Codex on 5090fe printed `You've hit your usage limit ... try again at 6:06 PM` at the end of the q91
audit. The block is recorded in the bridge's existing failover slot so the tick stops offering that
lane cards it cannot audit. Until 18:06 acceptance runs on Claude alone - roughly half the audit
throughput, and that, not the pass rate, is now the limiting factor.

q41 was re-audited after its fourteenth correction and returned DEFECTIVE again with a new finding
(no case splits the 30-lot gate and the 4x-peak gate across different IDs). Its escalation basis was
scoped to one further independent review, and that review has now happened. Per the SOP it goes to the
owner rather than into a sixteenth cycle: the corrective loop is not converging on this task and more
identical attempts are waste.

## Diagnosis of the six cards past the corrective limit

Run against the kept record, none of these six is failing because its arithmetic is wrong. Every one
of the current findings is the same shape: a rule that no case forces, so a wrong implementation passes
the whole suite. Each is also small - one or two cases - which is what makes the repeated rejection
pattern diagnostic rather than damning.

| task | rejections | newest findings | what one case would have to do |
|---|---|---|---|
| q05 | 15 | 1 | show that an add consumes the replenishment opportunity, so one depletion cannot be credited twice |
| q06 | 6 | 1 | put a target print outside the consumed prefix so a prefix-only sweep breaks the 3s window |
| q17 | 4 | 1 | give sessions unequal event counts so unweighted mean-of-session-means diverges from the weighted LOSO |
| q01 | 15 | 4 | exercise watermark discard, first-missing-seq, snapshot selection and the non-active-session filter |
| q14 | 9 | 3 | latch a gap/time violation on an otherwise acceptable mark, and isolate recv_time_ns ordering for market rows |
| q21 | 4 | 6 | exercise four separate gates, and replace inputs whose estimates fall outside their own confidence intervals |

The pattern is not defective work. It is an acceptance criterion without a completion predicate: any
contract with N rules has more than N ways to be under-tested, so "every rule must be falsifiable" is
satisfiable only asymptotically, and each audit pass finds the next one. That is exactly the condition
the SOP's two-attempt limit exists for, and it is why these are parked rather than cycled.

If the owner wants them closed, the cheapest path is one bounded final pass per task that adds the
specific case named above, followed by acceptance with any residual divergence recorded as a known gap
rather than triggering another cycle. q05, q06 and q17 need one case each. q41's two remaining findings
are also single-case (split the 30-lot and 4x-peak gates across different IDs on one side; add a
boundary where binary floats miss exactly 1/4).

## Correction to the commit record: 8b46fde contains twenty task directories, not seventeen

`8b46fde` says "seventeen correctives" and was made with `git add -A tools/campaign/ofeb100/tasks/`
while q83 and q85 were still being corrected in the same tree. It therefore also captured their
in-progress files, plus q04's PROBES.json. Nothing in it is wrong - `361ef78` finalises q83 and q85 and
every task in the tree validates - but the commit boundary does not match its message, and a reviewer
checking "which work landed in that commit" would find twenty directories.

The fix is procedural, not historical: from here, task commits name their paths explicitly instead of
sweeping the tasks tree. History is not rewritten, because a rewritten pushed branch is worse evidence
than a documented discrepancy.

## 14:40 ET — board reconciled: ten obsolete markers closed, four cards released

Ten lane markers (DS-WAVE-3..8, DS-REWORK-1..4) were still sitting in `blocked`. They tracked the
Codex authoring and rework lanes, both of which are off, they have no children, and nothing depends on
them any more because admission is decided by receipt, artifact hashes and probe evidence rather than by
a marker. Closed as *superseded, not accepted*, with that wording on each card.

Four real tasks were also blocked with no block kind: q49 is corrected and admits on current evidence,
so it was released to review; q24, q28 and q30 have genuine unclosed findings (1, 5 and 2) and went to
the DeepSeek lane instead of being left invisible in the blocked column. Blocked was hiding work in
both directions - cards that were ready, and cards that needed correction.

## 14:47 ET — state of the work, honestly

Accepted q-tasks: 23. Every card that is not accepted now falls into one of four buckets, and the
buckets are disjoint:

1. **admissible and queued** - 65 cards with fresh receipts, waiting only on a review lane.
2. **in corrective work now** - q03, q15, q39 (each rejected after its last correction).
3. **parked past the corrective limit** - q01 (15), q05 (15), q14 (9), q06 (6), q17 (4), q21 (4),
   q41 (15). Each has a recorded escalation basis scoped to one further review; that review has
   happened for q41 and it failed again. These need an owner decision, not another cycle.
4. **structurally blocked** - q51, which cannot be expressed in `ofeb-grade/1` because its entry takes
   two positional arguments, and MAINT-1.

The claim "no corrective work outstanding" was true for about eight minutes and then the queue moved,
which is the normal behaviour of an ongoing audit, not a regression. What is now fixed is that the
queue cannot silently grow: an admission needs a receipt bound to current artifact hashes, and a card
rejected since that receipt cannot be re-reviewed until the work actually changes.

Lane capacity is the binding constraint. Codex is out until 18:06 on its usage limit; Claude runs one
audit per five-minute tick. That is roughly twelve audits an hour against 65 admissible cards, so the
remainder is a matter of hours of subscription time, and no paid fallback will be used to shorten it.

## 17:10 ET — 2h20m unattended: the lane ran, the corrective queue did not

Between 14:47 and 17:10 the bridge audited 33 more cards unassisted: **37 audits, 4 SOUND, 33 DEFECTIVE**
(q89 14:15, q18 14:45, q69 16:15, q73 16:20). Every corrective queued at 14:47 still stood unexamined,
because nothing in the system corrects a card - only the supervisor dispatches that work. An idle
supervisor is therefore a growing DEFECTIVE queue, not a steady state.

State at 17:10: accepted 26, admissible 39, 26 cards carrying fresh findings, 7 parked past the
corrective limit (q01, q05, q14, q06, q17, q21, q41), 2 structurally blocked (q51, MAINT-1).

Twenty-six correctives went out in six parallel batches. The instruction that matters, learned from the
17-task batch that was re-rejected 15 times in the 15:00-16:00 window: write the wrong implementation
FIRST and confirm it passes the entire current suite, then add the one case that kills it. Batches that
start from the case rather than from the violation are what produced cases that did not discriminate.

Acceptance rate is unchanged at ~11% per audit. The method is not failing to work; it is working at the
rate the auditors' standard allows, which is roughly one acceptance per nine audits.

## Controlled handoff to DeepSeek Flash 1214 — 2026-12-14T23:10

Supervisor session hands off at a clean boundary. No gateway restart, no worker termination, no counter
reset, no repeated work. New admission from this session stops here; in-flight work continues.

**Branch and HEAD.** `ofeb100/stage1` at `c6009e85bd3546e6514cc8d617ae61cd1dc49e8f`.

**Assignments.** Accepted and frozen 26. Done-with-marker on the board 26 total. In review 32, ready 39,
triage 1, blocked 1 (q51, the two-positional-argument entry that `ofeb-grade/1` cannot express; plus
MAINT-1). At or over the run cap 45. With allowance remaining 28: q100 r1, q28 q30 q39 q48 q49 q87 q91
r2, q58 q60 q66 q68 q70 q72 q74 q76 q78 q80 q82 q84 q86 q88 q90 q92 q94 q96 q98 r3-q66-r4. HOLD and not
to be touched: q01, q02, q03, q05, q06, q14, q17, q20, q21, q22, q41.

**Active workers and leases.** All on the DeepSeek Flash lane: q52 first-line review pid 2540879;
q56 first-line review pid 2540980; q62 corrective run 5 pid 2541385; q64 corrective run 5 pid 2541578.
Leases are the four live entries in `state/runs.json`; the `state/claims` directory is empty, so nothing
else may launch a duplicate of these cards. Qualification jobs finished, so no GPU lease is held by this
campaign; :19297 and :18999 remain the owner's production lanes.

**Pending reviews and allowances.** 130 first-line reviews on record, every one returned with corrections
and none accepted. Eight owner-authorised runs are in play: q84 and q94 each hold one unused Codex-guided
run (already the authorised run, no duplicate written); q55 and q65 were dispatched at run 6 under
single-use owner authorisation; q56, q93, q52, q83 are authorised and queued. Single-use means the card
must sit at exactly the cap, so the run consumes the permission and no further extension exists.

**Qualification, both GPUs, single-shot, temperature 0, frozen subset.** GPU0 Basalt
`qwen4-35b-a3b` :19297 scores **17/26** (14/19 measured now plus 3/7 reused on a matching model id).
GPU1 `gsq-iq3s-candidate` :18999 scores **9/19**, not unioned with the earlier 2/7 because the model id
differs. All 10 GSQ non-passes are completion at the cap with zero content: q12 and q73 re-queried
directly return `finish_reason=length`, 8192/8192 tokens, empty content — the build spends the whole budget
in reasoning. That is budget exhaustion, not a wrong answer, and it is recorded as such. Basalt's five
mismatches are concentrated in duplicate and aggregate handling, replace-in-sequence, race between
pending acknowledgements, acknowledgement after a missing fill, and clustered-versus-dispersed bucketing —
ordering and duplication semantics, which is the same weakness the corrective findings describe.

**Latest owner directives.** Option C: preserve the existing SOP and stop unproductive review cycles; no
blanket runs, no counter resets. One bounded corrective run authorised for q84, q94, q55, q56, q93, q52,
q83, q65, reconciled against already-authorised work. Recover the qualification driver or write the
minimum thin adapter — recovery failed, adapter written and validated by reproduction. Keep the
engineering-value ledger; references are reusable candidates, not production-qualified. Preserve the
eleven HOLDs, production protections and run histories. No new infrastructure, policy, downloads, paid
inference or live trading.

**Next eligible actions.** (1) Let the four in-flight workers finish and reap them. (2) Dispatch the
remaining authorised cards as slots free — q84, q94, q56, q93, q52, q83 — coverage-only, `reference.py`
frozen unless a substantive reference defect is demonstrated. (3) The 28 cards with allowance are the only
material that may be corrected without a new owner decision. (4) Nothing else moves without authorisation:
45 cards are at cap and the first-line lane has accepted zero of 130, which is the open question for the
owner, not a work item for the next session.

**Safe to transition:** yes. Dispatch is paused by `state/PAUSE`; workers and their leases are preserved.

**Uncommitted at handoff.** 74 artefact files under six task directories are in flight and therefore not
committed: q52 (17 files), q64 (23), q56 (14), q62 (10), q66 (9), q83 (1). These are partial outputs of
live workers; committing them now would freeze a moving target. The next session commits them per card
once the worker has exited and the validator has passed. Nothing outside `tasks/` is dirty.

## Flash 1214 recovery — 2026-12-14 23:10 to 2026-12-15 00:07 ET

**Session/model route.** Session `local-6115b729c1acfb4ebd14` (started 23:12 ET) runs
`deepseek/deepseek-v4.1-flash-1214` through provider `nous`, base_url
`https://inference-api.nousresearch.com/v1`. Persistent `model.default` and `delegation.model` are both
`deepseek/deepseek-v4.1-flash-1214`, provider `nous`; the four bridge workers launched 23:09-23:12 and
every run after 23:35 are recorded in the profile state.db as 1214/nous with real token/API counts.
Auxiliary compression/review/approval/goal_judge/curator remain 1017 per owner instruction;
`fallback_providers` is empty; no metered API or extra usage.

**Why the prior session showed 1017.** Session `local-21dec280bfae7226f14c` started 10:32 ET with model
`deepseek/deepseek-v4.1-flash-1017` and ran until 23:11. The config snapshot `config.yaml.bak-20261214T152955Z`
(10:29 ET) still had `default: deepseek/deepseek-v4.1-flash-1017`; `config.yaml` was edited at 10:34 ET
(mtime) to 1214. A session pins the model it started with, so the older session correctly kept 1017 until
it ended. This was not a failed 1214 route or a Nous fallback; 1017 remains the disclosed rollback and
auxiliary model.

**15-minute scope control.** `ofeb100_bridge.py` now has `SCOPE_EVERY = 900`, records
`scope_revision`/sha, supervisor and delegation model, accepted/parked counts, active task IDs, in-flight
lanes, reuse receipt coverage and available metrics, and withholds all new admissions when the last read
failed or is older than 960 s (reaping and healthy workers continue). Verified consecutive live receipts:
23:35:56 ET sha `0369efbd01c338b9` (23169 chars), 23:50:56 ET (900 s later) and 00:05:57 ET (901 s later),
all `ok=true`, same live directive sha, supervisor/delegation 1214/nous, accepted_frozen 26, parked_hold 11.
The 00:05:57 receipt counted active tasks q94/q86/q76 and reuse receipts checked 3 / with_receipt 3.

**Handoff reconciliation.** The four workers from `runs.json` had already exited at 23:11-23:12 and were
reaped through the bridge's own reap functions: q52 and q56 first-line returned; q62 and q64 corrective
run 5 PASS receipt then first-line stale. `runs.json` is empty, no duplicate dispatch. The six in-flight
task directories (122 dirty files: 19 modified, 103 untracked, all inside the six task trees) were
validated (`VALIDATED PASS`, harness `028c9e9a90708a85`) and committed per card with explicit paths:
q52 `7543339`, q56 `097494e`, q62 `f52daa1`, q64 `7000435`, q66 `31583ce`, q83 `e85ba5d`.
All six single-use 5->6 owner authorizations had been consumed by the run-6 launches (q52/q56 23:06,
q83/q93 23:01, q55/q65 22:58); their JSON `consumed` flags were reconciled to true with the lifecycle
timestamp. q84 and q94 escalation records were reconciled against their unused guided runs and consumed
as runs 4-5 in this session; no duplicate record was created. Missing parked markers for q02, q03, q20,
q22 were restored, so parked_hold = 11 preserves all existing HOLDs (q01 q02 q03 q05 q06 q14 q17 q20 q21
q22 q41). All 26 frozen accepted task trees are byte-identical to `201d7d4` (checked every accepted task,
zero diff). The reuse gate now requires a REUSE_CHECK naming the current task tree; fresh receipts were
recorded for q62 q64 q66 q72 q78 q84 q94.

**Qualification reconciliation.** GPU0 `qwen4-35b-a3b`: 14/19 newly measured + 3/7 prior = 17/26
reconciled as the same model id and service, because qwenguard 19097 has `QG_UPSTREAM=http://127.0.0.1:19297`
and both `/v1/models` report `qwen4-35b-a3b` owned_by basalt, n_ctx 131072, loaded. GPU1:
19098 forwards to 18999 whose `/v1/models` id is `gsq-iq3s-candidate`; the earlier block named
`gsq-iq3s-262144`, so they are NOT unioned and the current single-shot score is 9/19. Ten GPU1
non-passes are 8192/8192 completion tokens with empty content/no fenced block; existing direct re-query
(q12, q73) returned finish_reason=length and zero content, while a trivial READY request returns stop,
so this is reasoning-budget exhaustion rather than a wrong answer or dead server. Minimum useful extra
comparison if the owner wants capability clarified: one separate single-shot block on those ten tasks
with a raised completion budget (e.g. 16384), same prompt/seed/temp/grader, kept separate from 9/19.
Not run; it needs specific owner authorization before any rerun or setting change. Paired 19-task map
(retained results only): GPU0-only pass q13 q18 q19 q33 q61; both pass q43 q47 q53 q57 q63 q69 q75 q77 q89;
GPU1-only none; neither q12 q45 q59 q71 q73. Prior 7: GPU0-only q07; both q08 q11; GPU1-only none;
neither q09 q10 q16 q23. Routing decisions: no local work manufactured; no local lane is used for
corrective authoring or acceptance; when both pass choose by measured time/token cost and availability,
neither -> DeepSeek 1214/escalation, deterministic scripts for exact mechanical work; GSQ recovery is
bounded-repair evidence only, not semantic authoring or acceptance authority.

**Codex / escalation evidence.** GPT-6.3 Astra Medium executed on 5090FE with codex-cli 0.177.3
(`5090fe-q91` audit log records model gpt-6.3-astra, provider openai, effort medium). A bounded
read-only consultation for q78/q84/q94 ran 23:29 ET, 47,262 tokens, and its guidance is appended to
`GUIDED-GUIDANCE.md` (commit `314c60f`). MacBook Air ssh timed out at 23:35 so secondary 5090FE was used;
no healthy worker was interrupted. Observed control gap, not changed in this recovery: `admit_corrective`
authorizes run 5 under a `codex_guided` escalation, so q66 q72 q76 q78 q84 q94 executed run 5 under
`codex_guided` without a per-card `claude_joint` record; task-specific Codex guidance now exists for
q78/q84/q94, while CLAUDE-JOIN.md is campaign-level only. Recorded for owner/next session rather than
silently weakening or rewriting the gate.

**Failed-work reassessment and adaptive priority.** Every current first-line/audit finding reviewed for
the priority tasks is a coverage gap (a rule no case falsifies), not wrong reference arithmetic; no
finding is attributed to 1017 by inference. Historical failures did include genuine reference/spec
defects already corrected (e.g. q14 precedence commit `79002db`), fixture correlation, prompt/spec
mismatch (q44 book-keyed baseline now stated; q65/q67 prompt register claims), and over-permissive
acceptance. Accepted frozen priority assets q12, q16, q77 are unchanged and not reworked. Exhausted
priority tasks with concrete open findings: q14 HOLD (10 runs; 3 findings; its state/mechanical receipt
does not match the current artifact hashes and must be regenerated inside any authorized run), q20 HOLD
(6 runs; 11 findings), q15 (5 runs; 6 findings), q44 (5 runs; 9 findings), q46 (5 runs; 2 findings),
q78 (5 runs including the new Codex-guided runs 4-5; 6 findings). A narrow owner authorization is
requested for one final bounded coverage-only run per task (fixtures/mutants only, reference.py frozen
unless a substantive reference defect is proven, executed probe 0/N -> k/M, independent acceptance
unchanged); no such run was started pending authorization.

**Autonomous work resumed, not duplicated.** The bridge resumed at 23:35 after PAUSE was removed and
ran the existing lanes on 1214: q62/q64 first-line returned (cap 5, HOLD); q66 run 5 PASS receipt then
first-line returned (cap 5, HOLD); q72 runs 4-5 then first-line returned (cap 5, HOLD); q78/q84
Codex-guided runs 4-5 then first-line returned (cap 5, HOLD); q94 run 4 first-line returned then run 5
and first-line returned (cap 5, HOLD); q86 run 5 PASS receipt, first-line started 00:16; q76 run 5
PASS receipt then first-line returned (cap 5, HOLD). Artifacts and receipt evidence for q66 `89eb1da`, q72 `4ab47fb`, q78 `2799a12`,
q84 `094f540`, q94 `f70dc26`, q86 `02d4d1c`, q76 `0bb1379` were validated and committed per card;
the worktree is clean while q86's read-only first-line review runs. No existing accepted task, HOLD disposition, run limit
or production protection was changed; no new infrastructure, dispatcher, policy, grading framework,
model download, paid inference or live trading was introduced. Next eligible actions: reap q76/first-line
results; owner decisions on the narrow coverage runs and optional GSQ raised-budget block; otherwise
queue is at cap/HOLD and no further autonomous corrective is admissible without a decision.

## Local-resource / subscription-conservation pass — 2026-12-15 01:08 ET onward

**Scope and cadence.** Read the live controlling comment directly at 01:08 ET: same
`0369efbd01c338b9` sha, 23,169 chars. The 15-minute receipt series continued with no gap:
00:20:57, 00:35:56, 00:50:55, 01:05:55 ET, every one `ok=true`, supervisor/delegation
1214/nous, frozen accepted 26, parked HOLD 11. No Codex or Claude call was made in this pass.

**Admission gate defect repaired (authorized correction restored).** Seven cards (q28 q30 q39 q48 q49
q87 q91) had completed one correction after an audit (2/3 worker runs), had a current first-line
review returning corrections on that exact revision, and were still refused by
`admit_corrective()` because the mechanical receipt timestamp was newer than the older audit
rejection. Patched the existing condition to allow the next bounded run only when
`first_line_state == "returned"`; existing admission suite 36/36 PASS; no run-cap, calibration or
HOLD rule changed. The bridge dispatched run 3/3 as allowed: q39/q49 corrective outputs validated,
receipted and committed `8d85b80`; q28/q30 `0c360fb`; q87/q91 `33b2332`; q48 run 3 was in flight.
Discovered during execution that `launch()` selected the older audit `latest_defects()` before the
current `lifecycle_findings()` for the worker prompt; fixed at 01:21 ET to prefer current first-line
findings when `first_line_state == "returned"` (compile OK, admission tests 36/36 PASS). The seven
run-3 prompts therefore addressed the older audit list and remain HOLD/cap for newer first-line
findings; no rerun was launched after the fix. q48's run 3 also validated PASS/receipt PASS with no
new artifact diff, still at 3/3. q39, q49, q28, q30 and q48 first-line reviews returned by 01:26 ET;
q87/q91 first-line reviews started 01:26 ET (read-only; artifacts committed `33b2332`). Mechanical
receipts for all six completed cards are PASS with hash match true (q28/q30 refreshed through the
existing validator/receipt path after a reaping race with a manual bridge invocation; no counter
changed). No counter reset or unauthorized run beyond the cap.

**Qualification — remaining previously authorized local work completed.** On the existing GPU1
production lane `:18999` (`gsq-iq3s-candidate`), under the same frozen single-shot conditions
(temperature 0, declared max_tokens/seed, task prompt verbatim, task's own grader, no retry), the
seven frozen-subset tasks absent from the 19-task block were measured: q07,q08,q09,q10,q11,q16,q23
-> 4/7 pass (q08 q09 q10 q11 pass; q07 q16 artifact with 8192/8192 completion tokens and no fenced
block; q23 mismatch 2/54 at missing_origin). Combined current candidate score: 13/26; the earlier
`gsq-iq3s-262144` 2/7 block remains separate and is not unioned. Basalt GPU0 remains 17/26. Neither
GPU service was restarted, reconfigured or downloaded; no raised-budget comparison was run. MacBook
Air SSH timed out at 01:18 ET and was not used; MINI-PC Hindsight `eng` bank was queried and its
recalled qualification/task facts matched primary records.

**Evidence deliverables (commit `6cfce63`).** `CORRECTION-RECONCILIATION-1214.md` reconciles the
latest review findings (343 outstanding across 71 non-accepted cards; 18 repeated, 325 newly
surfaced, 8 documentation/prompt/spec-text, 970 prior findings no longer present) and attributes
repeated rejection primarily to insufficient rule coverage, with a small reference-defect subset
and two supervisor-mechanics faults. `DR100-ASSET-RECOVERY-1214.md` indexes reusable adaptive/risk/
execution references by exact revision (Q12/Q16/Q77 accepted plus Q14/Q15/Q20/Q44/Q46/Q78 and the
critical safety set) and verifies E01–E10 hashes. `REVIEW-PACKETS-1214.md` prepares the outstanding
frontier decision packets (six adaptive coverage decisions; q27 reference-contract discrepancy)
and records that the mandatory independent acceptance queue has 0 admissible review cards, so no
frontier capacity was spent. Independent CPU reproduction in isolated copies confirmed 6/6 sampled
priority findings (Q14/Q15/Q20/Q44/Q46/Q78): spec-violating mutants passed 780/780 current
assertions, with witness differences recorded in `reproduce-1214-results.json` (scratch).

## 8192 completion-ceiling reconciliation — 2026-12-15 02:13 ET

Investigated the governing 8192 ceiling before any further qualification; report:
`BUDGET-CEILING-RECONCILIATION-1215.md`. The ceiling is the OFEB task contract, not Hermes,
QwenGuard, llama.cpp or the chat template: all 99 `task.json` files set `max_tokens: 8192`
(`STAGE1-BRIEF.md` at `bff05bd`, schema line 87, 13 prompts state 8192), and `qualify.py` at
`a8479c2` posts that value verbatim with no reasoning budget. The extension called `:18999`
direct (xhigh, no reasoning cap), so `max_tokens` (which includes thinking) was consumed entirely
by reasoning: 12 GSQ artifacts at 8192/8192 with empty content/no fenced block, not wrong answers.
The base 7-task block went through guard `:19097`/`:19098`; with client `max_tokens=8192` the
current guard clamps reasoning to 256 to keep the 7936 answer reserve, so neither path implements
the verified policy for an 8192 task cap.

Recovered December 6–7 receipts: GitHub #36 comments `7458389449` (wire `reasoning_budget_tokens`
2048→16384, `max_tokens: null`; no completion cap), `7458868006`, `7459157730`, `7459195495`,
`7460421501`; session `local-181e79090029f4ca67...` messages 100894/100977/100985/100803/100862;
local commit `f064268` (remove 32768 completion ceiling after live max 42,244 tokens); Hindsight
`eng` bank; baseline manifest/README (completion floor 16384, demanding 24576, higher when window
permits; no artificial reasoning cap) and Dec-7 GSQ candidate README (xhigh, no reasoning budget,
`max_tokens 16384`). **16384 is not a safe universal replacement:** the verified policy needs
separate reasoning budget + answer reserve (16384 + 8192 needs ≥24576 total), or window-sized
completion; 16384 fixed total would still cap reasoning to 8192 under the guard.

Existing `QUALIFICATION.json` is preserved: GSQ 13 pass / 1 genuine mismatch (q23) / 12
budget-exhausted artifacts (q07 q12 q13 q16 q18 q19 q33 q45 q59 q61 q71 q73); 13/26 vs Basalt
17/26 is not a capability ranking. Earlier `gsq-iq3s-262144` 2/7 remains separate (3000-token
cap, not unioned). Basalt 17/26 non-passes are actual mismatches below 8192, unaffected. No
benchmark was rerun, no task/grader changed, no production component or HOLD touched. The earlier
suggestion to test 16384 is superseded pending owner decision on a separately recorded recovery
policy and future suite authoring.

## Bounded corrected-budget qualification comparison — 2026-12-15 02:34–02:54 ET

Owner authorized one bounded comparison of the frozen 26 tasks x both 5090 lanes, once each,
under the verified Dec 6–7 QwenGuard context-aware policy (`MAX_COMPLETION=None`,
`MAX_REASONING=24576`, `RESERVE_ANSWER=8192`, no tools; client sends no budget fields).
Qualification-only QwenGuard instances `:19197/:19198` and capture proxies `:19397/:19398`
recorded exact wire payloads; production guards `:19097/:19098` were untouched. 7 prompts
(q07 q09 q11 q12 q16 q18 q19) had only their 8192 budget wording adapted for the request;
frozen task trees and hashes unchanged. Before execution exact prompt token counts and
allocations were prepared (GPU0 Basalt ctx131072 pref 542–2934; GPU1 llama.cpp ctx262144
pref 541–2933); wire max_tokens effective 127480–129991 / 258553–261064, reasoning 24576 both,
answer space 102904–105415 / 233977–236488; preflight wire verified on both lanes.

Results (full JSON `QUALIFICATION-CORRECTED-1215.json` and report
`QUALIFICATION-CORRECTED-1215.md`; historical `QUALIFICATION.json` immutable):
- GPU0 `qwen4-35b-a3b`: 22/26 accepted (17/26 historically; recovered q09 q16 q59 q71 q73;
  remaining mismatches q10 q12 q23 q45); 0 artifacts/incomplete/execution; 364,467 completion
  tokens; 16,566.68 tokens per accepted; wall 342.7 s; 231.09 accepted/hour.
- GPU1 `gsq-iq3s-candidate`: 20/26 accepted (13/26 historically; 7 former artifacts now pass
  q07 q13 q16 q19 q33 q59 q61; 5 former artifacts now genuine mismatches q12 q18 q45 q71 q73;
  q23 mismatch remains); artifact count 12→0, 0 incomplete/execution; 294,433 completion
  tokens; 14,721.65 tokens per accepted; wall 1174.1 s; 61.32 accepted/hour.
- All 52 final responses finish_reason=stop; wire verification all matched
  (`wire_verification_all_ok=true`); derived tokenizer token splits recorded (API usage gives
  total completion_tokens only); completion usage >16384 on 11 GPU0 / 7 GPU1 tasks (max 28,070 /
  27,856), confirming a fixed 16384 ceiling would still truncate. Overall wall 1174.1 s.
- Executed driver sha256 `aa06235e…`; state evidence under
  `/home/joe/.local/state/ofeb100/qualification-corrected-1215/`. Production QwenGuard PIDs
  unchanged; 65536 production guard ceiling discrepancy remains deferred. No budget sweep,
  download, production change, holdout access, or frontier call. Remaining authorized OFEB
  engineering work continues after publication.

## Accepted corrected comparison — routing, lessons, assets and owner decisions — 2026-12-15 03:45 ET

Owner accepted the corrected-budget comparison as completed evidence (exact protocol, wire
verification, qualification records and historical results preserved; no further qualification
or budget sweep). Completed follow-up within scope:

- **Routing evidence renewed:** `ROUTING-CAPABILITY.json` now carries the 26 corrected paired
  outcomes (19 both pass, GPU0-only q18/q71/q73, GPU1-only q10, neither q12/q23/q45). Basalt
  GPU0 is the default general-engineering lane (22/26, 231.09 accepted/hour); GSQ GPU1 is used
  for the demonstrated complementary capability q10 and as the concurrent alternative on
  both-pass tasks when GPU0 is busy. q45 (DeepSeek provenance exclusion, neither lane passed)
  routes to existing bounded escalation, not self-scoring. `routing.py`/`test_routing.py`
  updated; 12 tests pass. Unmeasured tasks are not interpolated.
- **Lesson retained:** context-aware allocation (max_tokens caps total generation including
  reasoning; separate reasoning 24576 + answer reserve 8192 + window-derived completion;
  `MAX_COMPLETION=None`; never fixed 8192/16384) stored in Hindsight as `OFEB-100
  qualification allocation lesson and corrected routing evidence` and in
  `ENGINEERING-VALUE.md` §7 / `BUDGET-CEILING-RECONCILIATION-1215.md`. Deferred production
  65536 discrepancy remains untouched; no production setting changed.
- **39 READY cards reconciled** in `OWNER-DECISIONS-1215.md` (full table + special review
  cards): 4 parked protected HOLD; 3 adaptive cap 5/5 (q15/q44/q46); 1 q27 reference at 5/5;
  7 stale-guidance cap 3/3 (q28/q30/q39/q48/q49/q87/q91); 4 at 6/6 (prior authorization
  consumed: q55/q65/q83/q93); 20 other capped 5/5 HOLD. Special q14 (parked review, 10 runs,
  no first-line) and q78 (review, 5/5) are the other two of the six reproduced adaptive
  defects. All 39 remain denied autonomous dispatch; no card/run state modified.
- **Minimum owner decisions requested:** D1 one coverage-only run each for q15/q44/q46/q78
  (existing valid escalations; q15/q44/q46 expire 18:04:18, q78 23:30:00; q14/q20 stay
  protected HOLD and remain reusable references; optional explicit HOLD exception only);
  D2 one bounded q27 reference/grader correction run with RED probe and existing claude_joint
  escalation (expires 18:09:19); D3 one current-findings corrective run each for the seven
  stale-guidance cards plus a single consolidated Codex-guided escalation prerequisite (or
  explicit owner stale-guidance escalation exception). This is the smallest set; no other
  authorizations requested.
- **Reusable DR100 assets:** `DR100-REUSABLE-ASSETS-1215.json` (41 references: 26 frozen
  accepted, 6 adaptive candidates, 8 safety/accounting candidates, q27 contract-open; exact
  reference sha256/entry points/cases), `DR100-ASSET-PACKAGES-1215.md` (packages and
  independently acceptable assignment packets D1/D2/D3); `ENGINEERING-VALUE.md` §7 updated to
  the accepted corrected block. Verification: routing tests 12/12 pass; hashes of
  `QUALIFICATION-CORRECTED-1215.json` (`77ee4e1f…`), `QUALIFICATION.json` (`d82342bc…`) and
  `FROZEN-SUBSET.json` (`d48e845e…`) unchanged; no production change, no new qualification,
  no new infrastructure, no protected HOLD altered.
- **Next action:** owner decision D1/D2/D3 (or explicitly none); bridge remains on the
  existing 5-minute tick with 15-minute scope enforcement; no autonomous dispatch eligible
  until one of the above owner decisions exists.

## D1/D2/D3 authorized executions — 2026-12-15 03:36–04:54 ET

Owner amended the controlling scope comment 7667150812 at 08:31:15Z with the narrow D1/D2/D3
exceptions and execution controls; updated body read back (26010 chars, sha256 91ffca6c…). Plan
and actionable RED/GREEN criteria recorded before execution in `EXECUTION-PLAN-1215.*`.

- Executed once each under single-use exceptions: D1 q15/q44/q46, D2 q27, D3
  q28/q30/q39/q48/q49/q87/q91 (11 runs). Q78 was parked before execution: escalation is
  Codex-guided only and CLAUDE-JOIN.md has no q78 Claude collaboration (mandatory D1 prerequisite
  unsatisfied), so no authorization was created and no run occurred. Q14/Q20 untouched.
- Local qualified GPU workers executed the corrections; Basalt hung twice (q46 attempt 1, q39)
  with zero GPU use/output and was voided under the dispatch-failure rule, then GSQ completed
  them; DeepSeek subscription was used only for mandatory first-line reviews. Q15 completed on
  Basalt. Q44/Q46/Q39 include voided dispatch-failure records; historical counters preserved.
- All eleven changed task trees validate `VALIDATED PASS` and have receipt PASS. Data hygiene
  only (recorded in report): q15 PROBES `.py` suffix normalized; q30 non-numeric mutant filenames
  mapped to validator-discoverable m4–m15 and PROBES updated; q49 added exact audit-defect
  citation quote already in spec.md.
- First-line review returned further corrections on all eleven: **0 newly accepted assignments**.
  Actual resolutions: q15 fixed prior 6 (2 new gaps); q44 closed 6 prior audit findings (5 new);
  q46 closed prior findings/provenance (3 new); q27 fixed fill-before-REPLACE_REQUEST reference/
  grader contract (receipt PASS 20 mutants/12 probes; 7 prior findings closed; 4 new gaps); D3
  q28 fixed prior findings (9 remain), q30 fixed text findings (6 remain), q39 addressed 5 listed
  items (5 remain), q48 fixed listed defects (3 remain), q49 fixed no-register disclosure (6
  remain), q87 closed baseline permutation (2 remain), q91 closed prior audit findings (4 remain).
  All single-use exceptions consumed; no further autonomous run eligible.
- Evidence report `AUTHORIZED-EXECUTIONS-1215.md`; manifest
  `DR100-REUSABLE-ASSETS-1215.json` updated with current reference hashes/case counts and
  outcomes; frozen 26 accepted trees and qualification records unchanged. All runs empty at
  closeout; production/guards untouched; 5-minute wake and 15-minute scope enforcement remain
  active. Next action: no eligible autonomous work; owner decision needed for any further
  coverage execution on the concrete blockers documented per card, otherwise reuse references.

## Requirement-driven coverage assessment checkpoint — 2026-12-15 09:35 ET

- Scope re-read 09:34:32 ET: comment 7667150812, 26010 chars, sha256
  5d48c1aa23d3c699ed4b22f2aab44f87fec43153795cd8c713ae91b6906305ef, updated 08:31:15Z,
  scope_revision comment-7667150812. Board counts: blocked 2, done 41, ready 39, review 35,
  triage 1; accepted frozen assets 26 unchanged, 0 new accepted assignments; active task
  IDs: none (deterministic assessment only).
- Requirement-driven coverage assessment completed for the 11 corrected assignments using
  frozen specs, current graders/cases, verified review findings and deterministic CPU
  probes. Mapped 78 requirement rows to existing tests; consolidated 53 material
  frozen-requirement findings plus 1 spec/reference clarification (q28-09) into one
  correction package per assignment; 5 additional material gaps proven with reference
  probes and scratch candidate mutants (q44 empty collections, q46 invalid-vs-unknown-leg
  precedence, q39 upper outer rule boundary, q87 floor type and empty-baselines precedence).
- Deliverables: `COVERAGE-ASSESSMENT-1215.json`/`.md`, `coverage-packages-1215/qXX.json`
  (11 packages) plus `ASSESSMENT-EVIDENCE-1215.json`, `COVERAGE-EXECUTION-REQUEST-1215.md`,
  and separate `BASALT-WORKER-DISPATCH-RELIABILITY-1215.md`. No capped corrective run was
  executed; no task tree, run counter, HOLD, protected HOLD, frozen asset or production
  setting changed. Minimum bounded request is one single-use coverage-only execution per
  assignment (P0 q15/q27/q44/q46 first), with q28 clarification required before its run and
  q30 prompt disclosure allowed; Basalt excluded from corrective dispatch pending separate
  clearance. Next action: owner decision on the request.

## Authorized coverage execution checkpoint — 2026-12-15 15:21 ET

- Scope comment 7667150812 updated 2026-12-15T17:59:30Z (28531 chars, sha256
  26d3ac16a4a8faca…) with the owner's 10-assignment coverage authorization; 10 scope rereads
  13:05:56–15:20:56 ET all ok/in_scope; q28 parked pending Q28-09; Basalt unused.
- Executed exactly one single-use coverage-only run each for P0 q15/q27/q44/q46, P1
  q30/q39/q48/q49 and P2 q87/q91 on the qualified GSQ local lane; all 10 VALIDATED PASS,
  receipt PASS, and committed independently (b01c111, fc401ef, 5a72b34, a716aba, 4e12db5,
  4a68bf4, ddaa4b3, e4deafe, 26b1dca, 58e03a5; pushed to ofeb100/stage1). 45 material
  findings executed; 52 cases added (410→462), 50 mutants added (199→249), 151 probes.
- Acceptance: 0 new acceptances; all 10 mandatory first-line reviews returned corrections,
  leaving 51 new first-line findings (q15 8, q27 6, q44 6, q46 3, q30 5, q39 3, q48 5,
  q49 3, q87 7, q91 5). No frontier audit initiated. Disclosures: q39 grader.py EXPECTED
  oracle entries updated only as directed by package q39 fix fields; q48 alt_correct.py
  one-line qty type check as directed by q48-03; reference.py/spec.md unchanged.
- Worker utilization: GSQ single lane sequential 13:03:13–15:13:31, 118.1 worker minutes over
  130.3 min span (90.6%); last first-line finished 15:19:17 (136.1 min total). No paid API,
  no qualification/download, no production/infrastructure change; 26 frozen accepted assets,
  Q14/Q20, HOLDs, run history and board counts preserved. Results record:
  `COVERAGE-EXECUTION-RESULTS-1215.md`; remaining first-line JSONs under
  `/home/joe/.local/state/ofeb100/firstline/`. Next action: no further autonomous run
  authorized; owner decision needed on the 51 remaining findings and Q28-09.

## Acceptance-convergence dispute checkpoint — 2026-12-15 15:49 ET

- Scope comment 7667150812 updated with owner STOP directive and dispute-packet controls:
  30662 chars, sha256 58b892c61bbd30e6e35c4e93220bba514ae99e752da32592a8178425a55ec02d,
  updated 2026-12-15T20:49:06Z. No further corrective execution or blanket batch authorized.
- Prepared compact technical dispute packet for Q15/Q27/Q46 at their exact current revisions:
  `DISPUTE-PACKET-Q15-Q27-Q46-1215.md` plus `dispute-packet-1215-EVIDENCE.json` (full
  hashes, historical lifecycle and latest review JSON hashes, 17 findings, independent mutant
  reproduction: 8/8 q15 at 204/204, 6/6 q27 at 50/50, 3/3 q46 at 58/58).
  Classification: 17/17 necessary missing tests of frozen requirements (B); 0 A/C/D, with
  Q27-1 and Q27-4 wording-clarity notes where adjudicator may prefer A spec clarification.
  On this sample Flash 1214 is applying explicit frozen requirements, not optional mutation
  expansion; acceptance remains 0 new (first-line returned on all three).
- Adjudication not dispatched: quota refresh at 20:48:29Z reports Anthropic no-credentials
  and OpenAI Codex reauth-required; local CLI logins exist but verified remaining capacity is
  unavailable. OFEB parked per owner directive in `OFEB-PARK-1215.md`; no local worker/GPU
  resource held; Q28-09 remains unresolved/parked.
- Separate records: `AUTHORIZATION-BOUNDARY-Q48-1215.md` (q48 `alt_correct.py` one-line
  change outside allowed_paths, preserved pending disposition) and
  `Q39-ORACLE-VERIFICATION-1215.md` (independent from-spec oracle matches 15/15 EXPECTED
  entries; commit 4a68bf4 changed only EXPECTED table, reference/spec untouched).
- Preserved: 26 frozen accepted assets, Q14/Q20 and all HOLDs, run counts, consumed
  authorizations, task revisions/evidence; board counts unchanged; runs.json empty;
  15-minute scope reread and five-minute wake remain active.

## Priority return checkpoint — 2026-12-15 20:05 ET

- Owner directive 2026-12-15: OFEB stays parked; preserve dispute packet, 26 accepted
  assets, candidate references, qualification results, HOLDs, run histories, unresolved
  findings; no further corrective batches/qualification campaigns; return available local
  engineering resources to P0-A (Hermes supervisor reliability/config control), P0-B
  (Rithmic–NinjaTrader bridge), P1 (Flow42 integration/adaptive trade management).
- Auth/subscription-capacity blockers recorded separately in
  `AUTHENTICATION-SUBSCRIPTION-CAPACITY-BLOCKERS-1215.md`; `no-credentials`/`reauth-required`
  in Hermes quota telemetry not equated with exhausted allowance. Local Claude Pro/Codex
  ChatGPT logins noted, remaining allowance unverified; adjudication remains parked.
- Priority scopes/ownership/acceptance/outstanding assignments read and recorded in
  `PRIORITY-RETURN-20261215.md`: no eligible existing assignment was dispatchable.
  P0-A: LS#80 still needs bounded provenance sentence at unchanged 4126aee6 (merge-control
  REVIEW label conflicts with PR evidence); LS#81 owner hold; profile main debug line
  observation; ai#7 protected hold/Gate E owner reboot; p0-stability OBS-W3 not dispatched
  (GPU0 reports loaded=false); HR-REPETITION operator HOLD.
  P0-B: PR #52 REWORK_REQUIRED at e4d3aa57 (containment blockers; base behind 1193f7c3);
  branches authored by RITHMIC BRIDGE ENGINEERING; bridge cards blocked/review.
  P1: PR #57 CHANGES_REQUIRED at 0ef3c5ed; #40 protected hold; #49 owner authorization;
  dr100-flow42-adaptive has no open issues/PRs and retains MINI-PC/raw-data restrictions.
- OFEB asset reuse classifications retained: Package A 26 frozen-accepted assets usable;
  Package B six adaptive candidates (q14/q15/q20/q44/q46/q78) coverage-open/not
  production-qualified; Q27 reference-contract-open/untrusted for cancel-replace.
- Resources: no OFEB worker/run active; qualification.lock absent; GPU1 GSQ loaded idle
  (:19098/:18999 200); GPU0 reports model unloaded (36 MiB) — no load/evict/restart.
  No new workstreams/cards/infrastructure created; no paid inference; no production or
  live-trading change. Scope readback unchanged at 30662 chars sha 58b892c6.

## Fleet engineering resumption coordination checkpoint — 2026-12-15 20:24 ET

- OFEB-100 remains parked; `runs.json` `{}`; no OFEB/corrective/qualification process or GPU lease. Preserved all 26 accepted assets, HOLDs, dispute packet, run histories and findings.
- Coordination recorded in `hermes-supervisor-profile#15` comment `7755714569`; routes posted to the authorized authors on `LLM-Setup#80` (`7755714826`), `LLM-Setup#39` (`7755715052`), `rithmic-nt8-bridge#52` (`7755715292`), `ninjatrader-forensics#57` (`7755715499`). Unchanged heads are explicitly not re-reviewed: #80 requires the single provenance sentence; #39 requires the 1–4 minimum rework (truthful API method, complete enumeration or explicit sampled_of 150, 401 gated row, deterministic generator); #52 requires rebase on `1193f7c334` plus the three accepted containment corrections; #57 requires both-direction/noise perturbation, per-quantity tolerance declaration/exact comparison, and independent `as_of` derivation.
- GSQ GPU1 lane availability handoff recorded in #15 comment `7755714569` to RITHMIC BRIDGE ENGINEERING through existing controls: lane active/idle (`:18999` `is_processing=false`, `:19098` health 200, `gsq-iq3s-candidate`), `qualification.lock` absent, `gpu1.claim` absent, 0 active admission leases. No lane/service/worker/lease mutation by HOLD/Merge; LLM Supervisor retains lane ownership.
- Basalt GPU0 restore determination requested from LLM Supervisor in #15 comment `7755714569` with read-only verified fingerprint: model `713ac2fb…`, engine `4362ea9a…` v0.7.1, profile `8fdf6b5f…`, config `185e6d01…`; service active but `loaded=false`; GPU0 36 MiB; MemAvailable 41.2 GiB; no qualification lease/claim; unit MemoryHigh 18 GiB/MemoryMax 48 GiB/MemorySwapMax=0. No restart performed.
- Official CLI auth reconciled at 2026-12-15T20:18 ET: Claude Code Pro (`claude.ai`) and Codex ChatGPT `claude -p` / `codex exec` minimal calls both returned `OK` rc=0 with no auth/429/usage error. Hermes quota telemetry still shows Anthropic `no-credentials` / Codex `reauth-required` (credential/route-read gap); remaining allowance unknown, actual exhaustion not observed; no credential change or paid fallback. Recorded in `AUTHENTICATION-SUBSCRIPTION-CAPACITY-BLOCKERS-1215.md`.
- Q27 classification reconciled in commit `b87644ca1fb2136f139017f35f7bceb8b63aa998`: current reference `0534ac25…` (25 cases; grader `b965729d…`, cases `18d9cf85…`); D2 `ae1cee9` closed the all-chain-order-IDs-known contract issue; six first-line coverage findings remain, so Q27 is coverage-open reusable reference semantics only, not independently accepted or production-qualified. Updated `DR100-REUSABLE-ASSETS-1215.json`, `DR100-ASSET-PACKAGES-1215.md`, `PRIORITY-RETURN-20261215.md`; historical packets marked inactive under OFEB park.

## Fleet execution results — 2026-12-15 23:45 ET

- LLM Supervisor role resumed in its existing terminal and pushed corrected heads:
  - `LLM-Setup#80` `639d78393ad77ec7eac422c9b01483b46e8d817c` (only +2 lines exact provenance sentence in `results/revalidation-2026-12-12/README.md` §2; diff verified).
  - `LLM-Setup#39` `933f579d3b6494cb1fa2015a1791d26a7437fd7b` (draft; deterministic `scripts/qwen4_lora_registry.py`; live listing 202 unique IDs, registry 213 = 105 prior + 108 listing-only, 11 absent retained, 2 HTTP 401 gated; live API re-check 202; `inventory_blob_sha` `141dfecec5b64a5092c53e35a221588723f26c90` recomputed and matches; descendant/artifact `complete:false` honestly retained).
- Basalt GPU0 restored under existing authorized lifecycle controls after LLM Supervisor read-only determination (issue #15 comment 7758810072): `configs/engines/manage.sh restart` exit 0 at 23:17:20 ET, MainPID 727216 owns `:19297`, `/health` `loaded:true` `qwen4-35b-a3b` ctx 131072, GPU0 23,260 MiB, GPU1 unchanged 25,108 MiB; config/engine/model/unit hashes unchanged; `manage.sh stop` rollback not invoked. Receipt issue #15 comment 7759127212.
- RITHMIC BRIDGE ENGINEERING resumed in its existing terminal and pushed:
  - `rithmic-nt8-bridge#52` `da1e6cca2714b46c9ea59e8df2be5a56aea064e4` (rebased on main `1193f7c3`; endpoint assertions, endpoint whitelist, layered containment). HOLD/Merge independently ran containment_runtime_check PASS, verify_addon_host_no_order PASS (41 controls), bi18-battery-run PASS=15 FAIL=0, accept.py 32/34 PASS/0 failed/2 named host skips (exit 2 INCOMPLETE); Rithmic reports Windows battery PASS on herdr-mini-pc at this head; HP-LAPTOP SSH unreachable.
  - `ninjatrader-forensics#57` `aedd6c0c419bc757a3ad3e99ce76d8daee2e483d` (bidirectional/noise perturbation, declared tolerance + exact compare/refusal, independent `as_of`). HOLD/Merge independently ran self-test 101 OK, mutants all 24 KILL/0 survivors, demonstrate-leak causal pass/leaky fail.
  - Receipt issue #15 comment 7759488120; PR comments 7759491906 (#80), 7759492140 (#39), 7759492415 (#52), 7759492690 (#57). No merge or self-acceptance; fresh independent exact-SHA acceptance remains required for integration. OFEB remains parked (`runs.json` `{}`, no qualification lock).
