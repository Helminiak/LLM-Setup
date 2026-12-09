# Gateway maintenance boundary — 2026-12-09

Owner authorization: *"I authorize a controlled gateway restart after successful pre-maintenance checks and
completion of the current endurance interval. This authorization is for the gateway maintenance operation,
not unconditional BASE-GSQ-002 activation or unrelated protected changes."*

Scope of the operation: **restart only.** No unit-file edit, no drop-in, no configuration change, no database
migration, no Hermes version change. The checkout SHA, the unit fragment and `state.db` are recorded before
and after so "nothing else changed" is checkable rather than asserted.

## Why a restart is needed at all

`hermes --profile <name>` fails with `storage_unavailable` for profiles created after the gateway started,
because the running gateway (PID 8420, up since 2026-12-08 17:13:46) holds a retired `state.db` WAL
generation. New profiles therefore cannot be dispatched through Hermes at all, which blocks the MacBook Air
worker and any fourth worker from receiving real assignments rather than being served ad hoc over HTTP.

## Pre-maintenance checks — all must pass

| check | evidence | measured 2026-12-09 20:14Z |
|---|---|---|
| endurance interval complete | `endurance-production/progress.json` `elapsed_h >= 3.9` | 3.773 h and still running; **not yet** |
| no active kanban leases | `hermes kanban list --status running --json` | `[]` — 0 running |
| gateway healthy before the operation | `GET 127.0.0.1:8642/health` | `{"status":"ok","platform":"hermes-agent","version":"0.23.6"}` |
| pre-state snapshot | `gw-pre-<stamp>.txt`: unit state, `state.db` sha, unit-file sha | captured by the script |
| Hindsight reachable, not restarted | fallback endpoint probe | recorded, non-fatal |

## The operation

`/home/joe/.local/state/hermes-gw-maint.sh` — verifies every check above, aborts on any failure, restarts the
unit, waits up to 120 s for `/health`, and writes pre/post state to `~/.local/state/gw-*.txt`.

**It must run outside the gateway process tree.** Hermes' own terminal guard refuses to execute any command
that restarts the gateway from inside it, and the refusal is correct: the SIGTERM would propagate to the
child and kill it mid-operation. The script therefore runs as a detached transient unit:

    systemd-run --user --unit=hermes-gw-maint --collect /bin/bash /home/joe/.local/state/hermes-gw-maint.sh

`systemd-run --user` is verified working on this host (probe unit started and collected cleanly). The unit is
parented by `systemd --user`, not by PID 8420, so the restart cannot kill it.

## Rollback

The unit is `Restart=always`, `RestartSec=5`, so a crash-loop self-heals without intervention. If the gateway
does not come back healthy:

1. From a shell outside Hermes: `systemctl --user restart hermes-gateway`.
2. If it still fails: `systemctl --user status hermes-gateway -l` and `journalctl --user -u hermes-gateway -n 100`.
3. `state.db` is unchanged by a restart (sha recorded pre/post). If it were damaged, the pre-state sha
   identifies the exact file to restore from backup — no migration is performed by this operation.

## Post-restart verification (items 5 and 6 of the directive)

Healthy endpoints are explicitly not sufficient. Each of these must be demonstrated with real work:

1. **Discovery** — `hermes profile list` sees every profile; `a2a_discover` sees the peers.
2. **Authentication** — a worker completes one tool-using turn under its own credentials.
3. **Dispatch** — a Kanban card is claimed by a dispatcher-spawned worker (not by me driving it).
4. **Native tool execution** — the worker runs a real command and returns its output, not a description.
5. **Receipt collection** — the completion event and its receipt are readable from the board afterwards.
6. **Persistent connectivity** — the same worker survives a disconnect and reconciles rather than
   re-running the task.
7. **Four workers simultaneously** — GPU0, GPU1, MacBook Air, MINI-PC each holding a real assignment at the
   same time, with each result independently checked.

## Known constraints recorded before the operation

- The MacBook Air worker's endpoint is verified (17.4 tok/s, correct tool calls) but its Hermes profile has
  never been dispatched. The restart is the test of whether dispatch works, not a formality.
- MINI-PC runs a GTX 1080 Ti with Bonsai on :5800 under `herdr-mini-pc`; a fourth assignment there is bounded
  by that card, not by the 5090s.
- Hindsight is **not** restarted here. Its correction is prepared and separately reviewed; the maintenance
  boundary for it is a different operation with its own acceptance.
