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

## Codex account failover (permanent policy)

The two Codex accounts are not interchangeable workers; they are subscription entitlements that run out at
different times. The bridge treats a quota block as an eligibility fact, not as a stop:

    a host is ineligible while state.json quota[host] > now
    the other account becomes primary for exactly as long as that block lasts
    MacBook Air is still the permanent primary: when its reset passes, the block expires and it is
         offered again ahead of 5090FE, with no owner action

A provider usage limit seen in a run log parks that card in native `scheduled` with the stated reset time, so the
card returns by itself. Recorded example: q03 scheduled to 2026-12-13T15:03 when the Mac allowance hit 2 %.

### Model selection — Astra Medium, per the 2026-12-13 owner amendment

The owner directed **GPT-6.2 Sol High** for all automated dispatch, with **GPT-6.3 Astra reserved for manually
authorized sessions** and never used for automatic dispatch, fallback or escalation. The bridge now enforces the
second half of that absolutely: automated dispatch is always `model_reasoning_effort=high`, and a card's priority
never raises it to xhigh.

**Cause: a stale executable, not an entitlement.** The automated path resolved to a 0.162.1 recovery copy under
`~/.local/state/codex/herdr-workspace/recovery/`, while two newer installs were present. The interactive session was
already running a newer client, which is why the same account served a model the automated path could not request.

    automated then   0.162.1   gpt-6.2-sol -> model_not_found / model_not_in_accessible_catalog
    nvm node24       0.177.3   gpt-6.2-sol -> accepted
    node22 install   0.174.0   present, unused
    macbook_air     0.177.3   gpt-6.2-sol -> accepted (then correctly refused for quota, not for the model)

The bridge now pins the executable (`OFEB_CODEX_BIN`, default the 0.177.3 install) as well as the model, and both are
proven through the exact non-interactive path it uses:

    codex exec -C <packet> --sandbox workspace-write --skip-git-repo-check \
        -c model_reasoning_effort=high -c model=gpt-6.2-sol ...
    -> BRIDGE-OK, 6,420 tokens

No CLI upgrade was needed and none was performed: authentication, configuration and CODEX_HOME are untouched, so
there is nothing to roll back. `OFEB_CODEX_MODEL=gpt-6.1-sol` remains available as a fallback if the account's
catalog changes again.

### A launch is not a dispatch

`launch_confirmed()` reads a run's log twelve seconds after start and refuses to record the card as running if it
carries a model rejection, an authentication failure or a quota wall; the process is stopped, the card is reopened,
and the log tail is attached as evidence. Before this, fifty minutes of rejected 5090FE dispatches were booked as
productive running cards — the same error as trusting an exit status instead of an output.


### Astra Medium pinned (owner amendment, 2026-12-13)

Default for automated dispatch on both accounts is **gpt-6.3-astra at medium**, with the executable pinned to the
0.177.3 install. Effort never rises by itself: not on a card's priority, not on escalation, not on retry. Astra High
and Extra High remain owner-authorized only.

Verified through the exact non-interactive form the bridge uses, on 5090FE:

    codex exec -C <packet> --sandbox workspace-write --skip-git-repo-check \
        -c model_reasoning_effort=medium -c model=gpt-6.3-astra ...
    -> BRIDGE-ASTRA-MEDIUM-OK, 6,410 tokens

MacBook Air (0.177.3, same model family) could not be confirmed the same way: its five-hour allowance was exhausted
and the API refused on quota, not on the model — `usage limit ... try again at 3:03 PM`, with no model rejection in
the response. That is a quota wall, so the Mac's Astra availability is **unconfirmed** until its first dispatch after
15:03. `OFEB_CODEX_MODEL` and `OFEB_CODEX_EFFORT` override both constants if the catalog changes.

### A closing verdict is not any occurrence of a word

Workers legitimately write `BLOCKED:` notes inside reports that end `VALIDATED`, and the reaper read any occurrence,
so four sound cards were marked blocked — q01, q02, q04 and BB-1, the last being the backbone fix itself. The verdict
is now taken from the closing lines only, and a delivered RECEIPT.md outranks a mid-report note. All four were
unblocked and returned to the queue.
