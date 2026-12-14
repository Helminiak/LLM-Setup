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
