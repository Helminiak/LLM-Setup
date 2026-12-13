# Native Kanban integration — what is native, what is bridge, and why

## Why a custom mechanism existed at all

Two reasons, only one of which was a good one.

The good reason: our authors are the Codex CLI on two machines and the Claude CLI for independent
acceptance, under existing subscriptions. The native dispatcher runs a Hermes agent turn on a
profile's configured model; nothing native launches an external CLI process. A bridge to launch
those processes was unavoidable.

The bad reason: I let that bridge also become the task-state authority, holding assignments,
active workers and outcomes in a JSON file. That duplicated what Kanban already does properly and
better, and it is why the owner's question was right. Kanban owns cards, atomic claims, leases,
heartbeats, dependencies, review transitions, blocking and scheduling. A JSON file owns none of
that and cannot be inspected by anyone else.

## What is native now

    board        ofeb-100, every assignment is a card: q01..q100
    claim        hermes kanban claim <id> — atomic, so a second tick or process cannot take
                 the same card. This replaces the JSON active map for duplicate prevention.
    lease        the claim carries a TTL; a dead worker's card returns to ready by itself
    heartbeat    hermes kanban heartbeat --note, posted while a CLI worker runs
    review       request-review when a run reports VALIDATED, request-changes when independent
                 review rejects, block when an author reports BLOCKED
    schedule     a provider usage limit parks the card with --until <reset>; Kanban promotes it
                 when the time passes. That is WAITING_QUOTA as a native state, not a stop.
    tracing      every card carries its domain, author, state at import, limitation and blocker

    $ hermes kanban --board ofeb-100 list
    100 cards: ready 64, review 33, blocked 2, running 1

The six assignments the independent review rejected are cards in `ready` again, which is how the
correction queue is now represented: not a private list, but the board.

## What is still a bridge, and what it may not do

    job      OFEB-100 Kanban executor bridge (zero-model)
    script   ~/.hermes/profiles/hermes-supervisor/scripts/ofeb100_bridge.py
    mode     no-agent cron every five minutes; no model turn, so a tick costs zero tokens
    scope    read ready cards → native claim → launch the CLI → heartbeat → post the log tail and
             move the card to review, changes, blocked or scheduled

The bridge keeps run metadata (pid, log path, packet) only so it can reap its own process. It does
not decide what is eligible, what is in progress or what is accepted: those answers come from
Kanban on every tick, and a card it cannot claim it does not run.

It may not accept its own work: a VALIDATED log only moves the card to review.

## Limitation found, stated rather than worked around

`kanban.dispatch_in_gateway=false` in this profile's config. Native dispatch is therefore off, and
cards sit in `ready` until something claims them. Turning it on requires a gateway restart, which
is out of scope here and would let the dispatcher pick up cards from other boards — 489 done and 84
blocked on dr100-engineering-control alone. The legacy standalone daemon would be a second
scheduler competing with the gateway.

So the bridge performs dispatch for this board only, while the lifecycle stays native. If native
dispatch is enabled deliberately later, the bridge reduces to launching CLIs and nothing else.

## Herdr

Evaluated as an optional session-visibility layer only. Not adopted, nothing migrated.

## Not done, deliberately

- No direct writes to kanban.db; every change went through the CLI.
- No new orchestration framework, no second board per stage, no parallel authority.
- The paused JSON watchdog (f80d0d6b7c4e) is retained only as a fallback and is not scheduled.

## Scope re-read every twenty minutes

The bridge re-reads the controlling scope comment (`issues/comments/7667150812`) whenever twenty
minutes have passed since the last read, and appends a receipt to
`/home/joe/.local/state/ofeb100/scope-reads.jsonl`: timestamp, character count, content digest and
whether the fetch succeeded. It costs one API call and no model tokens, and it runs whether or not
any worker is busy, so a supervisor returning from compression can see when the scope was last
read rather than assuming it.

## Two defects found by running it, not by reading it

**A silent model change broke a lane.** The architectural session left `~/.codex/config.toml` pointing at
`gpt-6.3-astra`, which this account cannot use; every 5090FE dispatch between 12:14 and 13:05 failed with
`model_not_found` while the board showed cards as running. The bridge now pins the model explicitly
(`-c model=gpt-6.1-sol`, overridable with `OFEB_CODEX_MODEL`), verified with a live dispatch. A lane that reports
success and produces no work is the same failure this campaign keeps meeting in graders: exit status is not evidence.

**A rejected card was audited forever.** `request-changes` does not remove a card from the review column, so the next
tick handed the same card back to Claude — the same review, the same subscription, no progress. A DEFECTIVE verdict now
follows with `reopen-review`, which returns the card to rework. Observed immediately: the queue advanced from q01 to
q02 instead of repeating q01.
