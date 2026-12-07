# llama-swap "What's really running": local sampler, BASALT adapter and fleet monitor

`llama-swap-reality.py` is the monitoring sidecar on loopback port 18080. It proxies llama-swap
(`:8080`) unchanged, injects one sidebar tab, and serves `/_reality/`. This build reconciles two
lines of work:

- **main** (through `8b09964`): the BASALT adapter and its independently reviewed corrections to the
  local token-rate sampler;
- **PR #34** (`067f6d0`): a fleet monitor covering 5090FE GPU 0 and GPU 1, MINI-PC and MacBook Air.

Main's local sampler is kept as it was. The fleet monitor is added beside it with its own state and
lock, and the same correctness rules apply to both.

## Endpoints

| Path | Source | Content |
|---|---|---|
| `GET /_reality/status` | main | Local GPUs, model servers (llama.cpp and BASALT), ownership, VRAM attribution |
| `GET /_reality/tps?window=N` | main | Local token-rate history, `now`/`avg`/`peak`, BASALT `last` completed request |
| `GET /_reality/fleet` | PR #34 (new path) | Per-host health, per-model lifecycle state, live slot-counter rate |
| `GET /_reality/`, `/_reality/inject.js` | both | Page with a fleet card above main's chart and server cards; the injected tab |

PR #34 replaced `/_reality/status` and `/_reality/tps` with the fleet payload. This build moves the
fleet payload to its own path, `/_reality/fleet`, so main's response shapes stay unchanged. The three
telemetry paths accept only `GET` and return 405 for any other method. Other paths still go through
the transparent proxy, which is **not** a read-only authorization boundary. Access control for proxy
clients remains a separate operational gate.

## Local sampler (main, unchanged)

- **Process discovery.** A model server is either `llama-server` or a BASALT serve process
  (`python3 -m serve.server` with an engine binary ending in `bin/basalt`). Unrelated CUDA processes
  are not model servers.
- **Ownership.** `managed_ancestor()` walks a bounded ancestry (12 levels), so a server wrapped by a
  shell or launcher under llama-swap still counts as managed.
- **GPU attribution.** Each compute process counts once, under the model server that is it or one of
  its ancestors.
- **Slot reads.** `get_slots()` returns `None` unless the response is HTTP 200 with a JSON list.
- **Sampling.** `sample_once()` runs one round. A failed read clears that port's slot baselines and
  produces no sample. An accumulator for a server that is not observed this round expires.
- **Replacement.** `PORT_OWNER` tracks `(pid, alias)` per port. When either changes, the port's slot
  state, accumulator, `LAST` and `LAST_T` are reset.
- **Stale versus zero.** An observed idle server reports `now: 0.0`. A server with no sample in the last
  2 s reports `now: null`. The total's `now` sums fresh models only.
- **BASALT.** BASALT counts `generated` while `decoding`, and a backwards counter means a new request.
  `/v1/status` `last_timings` is polled at most every 5 s and appears as `stats[alias].last`.

## Fleet monitor (PR #34, adapted)

- **5090FE** uses llama-swap's `/running` for managed identity and for the `loading` and `unloading`
  states. It reads `/slots?metrics_only=1` directly from loopback backends (never through the
  model-selecting proxy). Allocation comes from NVIDIA process-to-GPU data, and one backend spanning
  both GPUs is one row. Servers that are not managed are read directly. Ownership comes from main's
  `status()`, which uses `managed_ancestor()`.
- **MINI-PC** is read over the existing SSH route (`herdr-mini-pc`) by running `mini-runtime-probe.py`
  there. The probe reads authenticated loopback `/running` and `/slots`. It outputs only allowlisted
  fields (no prompts, generations or bearer key). Each line is validated by `mini_line()` (numeric,
  finite, at most 2.5 s old, not in the future, well-formed) before it is published.
  - **Process identity.** The identity is the listener PID (from `netstat`, read fresh on every
    sample and never cached) plus the process creation time (`GetProcessTimes`, live processes only).
  - **Listener resolution.** `parse_listener()` resolves the PID for the exact address the probe
    reads, `PROBE_HOST` = `127.0.0.1`, which `read()` also uses. Only IPv4 TCP `LISTENING` rows on
    exactly that port count. A listener bound to `127.0.0.1` itself wins. Without one, a `0.0.0.0`
    wildcard is accepted only if a single PID holds it. Listeners on other addresses (a LAN IP,
    `127.0.0.2`) are ignored. Two or more PIDs at the deciding level are ambiguous and leave the
    identity unverified.
  - **Verification.** The identity is read before each `/slots` read and checked again after it. If
    the same live process does not hold the port on both sides, or the creation time cannot be read,
    the row's `id` is `null` and no rate is computed. Only the GPU label is cached (3 s, same PID only).
- **MacBook Air** state and slots come from the registered worker endpoint over HTTP. llama.cpp's
  `/health`, `/slots`, `/props` and `/v1/models` expose no PID or start time, and the model ID
  survives a restart. No process instance can be verified, so the Mac reports its runtime state
  (idle, prefill, generating and so on) but **never a tokens/s rate**. PR #34 did show Mac rates, but
  they could span two processes. Restoring them needs a host-side identity source, such as a Mini-style
  probe, which is not part of this build. An unrecognised model reports unknown allocation.
- **Identity rule (all hosts).** `publish()` uses and stores counter history only for a row with a
  verified identity. A row with `id: null` (Mac, an unverified Mini sample, or a managed 5090FE runtime
  with no matching process) reports a phase but no rate, and leaves no baseline behind.
- **States**: `idle`, `prefill` (prompt processing), `generating`, `loading`, `unloading`, `offline`,
  `unavailable`.
- **Rates.** A rate requires a positive counter delta on the same slot and the same task within 2.5 s.
  The first sample of a task, a stationary counter, a task change, or any stale data gives no rate.
- **Retired aliases.** `basalt-deepseek-v41` and the two `basalt-qwen38-flash-*-vision` aliases are
  excluded from the fleet view and hidden in the injected llama-swap navigation. The local sampler and
  `/_reality/tps` still report anything that is actually running.

Probe load (estimated from the loop intervals, **not measured**):
- **5090FE.** The local sampler (about 4 reads/s) and the fleet poll (about 2.5 reads/s) both read
  each backend's `/slots`, so per-backend slot polling rises from about 4 to about 6.5 reads/s. Each
  fleet round (about 2.5/s) also runs `status()`: two `nvidia-smi` calls plus `/proc` scans, and
  `/health` (llama.cpp) or `/health` and `/slots` (BASALT) per server.
- **MINI-PC.** Per ready backend per round (about 2.5/s): one `/slots` read and two `netstat` calls
  (before and after), two process-time lookups, and two `nvidia-smi` calls at most every 3 s.

Residual (5090FE): the local identity (PID and `/proc` start time) is re-read every round by
`status()`, but it is not re-checked after the slot read. A replacement inside that window of a few
milliseconds is not detected within that one round.

## Reconciliation note: main's corrections in the merged file

Line numbers refer to `llama-swap-reality.py` at this commit.

| Main correction | Where it lives | Applied to the fleet layer as |
|---|---|---|
| `get_slots` returns `None` unless HTTP 200 with a JSON list | `get_slots()` L234–243 (L238, L241), unchanged | `backend_sample()` L472–488: the same rule, plus each row must be an object (L476) |
| `PORT_OWNER` resets slot state, `ACC`, `LAST`, `LAST_T` on PID or alias change | `sample_once()` L253–263, unchanged | Verified process-instance identity: 5090FE `local_sample()` L537 (PID and start time, `null` if no matched process); MINI-PC probe PID and creation time checked before and after each read; Mac `null`. `publish()` L589–591 trusts history only for a non-null identity |
| `managed_ancestor()` bounded ancestry for wrapped servers | `ancestors()` L72, `managed_ancestor()` L84, used in `status()` L176 | `local_sample()` takes `managed_by_llama_swap` from `status()`. PR #34's inline `swap_pid in ancestors()` is not used |
| `sample_once()` extracted; a failed read clears baselines | `sample_once()` L250, failed read L272–276, expiry L302 | `publish()` L574–598: `counters` holds only identities just observed generating, so a failed read drops the baseline |
| Stale versus zero distinguished | `tps_payload()` L344 (stale gives `null`), L353 (the total sums fresh models only) | `fleet_payload()` L682: a stale or future snapshot gives `unavailable` with no models or rates |
| `_RETRACT`-style helpers | Not part of the telemetry file. `_RETRACT` / `_RETRACT_ANY` are in `bench/bench_basalt.py`, which this reconciliation does not change. PR #34's branch predates them, and none of its bench deletions were taken | n/a |

Further tightening in this build: `status()` now reads `/running` through the strict `get_running()`
(HTTP 200 and a `running` list) instead of accepting any parseable body. `mac_sample()` rejects data
rows that are not objects and no longer matches on an empty `loaded_file`.

## Validation

Re-executed here (offline, stdlib `unittest`, mocks and fixtures only; no network, GPU or live
service):

- `test_reality_basalt.py`, 70 tests:
  - main's original 22 tests, unmodified;
  - PR #34's 20 fleet acceptance tests, re-run against this merged module (its 6 detection and
    attribution tests duplicate main's and were not copied twice);
  - 10 new reconciliation tests. They cover: process replacement on the same port, failed-read
    baseline clearing, the `get_slots` acceptance rule in the fleet layer, `local_sample` inventory
    rules, strict `/running` in `status()`, Mini line validation, Mac identity handling, the endpoint
    layout, GET-only telemetry, and retired-alias injection.
  - 10 cycle-2 remote-restart tests. Mac restart with a reused task ID (counters 5 to 50): no rate.
    Mini: a new PID, a reused PID with a new start time, a replacement during the read, and an
    unverifiable start time each give no rate. Also covered: no PID from cache, fail-closed
    `process_start` off Windows, and a 5090FE runtime with no matched process gives no rate. A stable
    Mini instance is measured (10.0 tok/s), which shows the restart tests do not pass trivially.
  - 8 cycle-3 listener tests through the **real** `listener_pid()` / `parse_listener()`. Only the
    `netstat` text and the Windows-only start-time lookup are faked. They cover the reviewer's repro
    (LAN listener PID 100 listed first, loopback PID 200 to 300 with a reused task: no rate), a stable
    loopback listener (measured) and a unique wildcard (measured). Also covered: an exact binding wins
    over a wildcard, and ambiguous or foreign listeners leave the identity unverified (two wildcards,
    two exact, LAN only, `127.0.0.2`, a port prefix or suffix, TCPv6, none). Finally: a replacement
    during the read, the same PID on exact and wildcard, and `read()` targeting `PROBE_HOST`. The
    cycle-2 restart tests mock `listener_pid` and cover only the identity logic around it.
- Mutation spot checks (bytecode cache cleared per run): weakening each of the following made the suite
  fail: the PID identity, the slot HTTP-200 rule (main and fleet), strict `/running`, GET-only, Mini
  line validation, the Mac null identity, the null-identity guard in `publish()`, the Mini post-read
  verification, the start time in the Mini identity, the Mini PID taken from cache, and the unmatched
  5090FE identity. The cycle-2 tests fail against `446f683` (3 failures, 7 errors).
  Cycle-3 parser mutants were also caught: any address treated as wildcard, exact and wildcard
  merged, ambiguity resolved by picking one, a loose port match, and `read()` on another host. The
  TCPv6 filter mutant survives because `[::]` never matches either accepted address, so that check
  is defence in depth. Against `d7c3ec3`'s probe the reviewer repro fails: it binds
  `x/9000/100/1001`, the LAN listener.

Historical (not re-executed here, produced against PR #34's **pre-reconciliation** monitor at
`067f6d0`, before main's corrections were merged in):

- PR #34's unit-test transcript (`evidence/unit-tests.txt`, 26 tests) and the 15/15
  acceptance result.
- The screenshots (`before`, `after-idle`, `generating-gpu0/gpu1/mini/mac`, `simulated-states`) and
  `live-observations.json` from 2026-11-30.
- Main's earlier live BASALT check on 5090FE (VRAM within about 90 MiB of `nvidia-smi`, about 39 tok/s
  live and 42.4 peak during a 220-token generation, return to 0.0).

None of these artifacts is copied into this branch. They remain at `067f6d0` and in main's history.
This build has **not** been deployed or observed live. The live claims above are not evidence for it
until it is redeployed in an approved window and re-observed.

Run: `/usr/bin/python3 -I -m unittest discover -s . -p 'test_*.py'` from this directory.

## Known differences

- The local sampler's average counts generated tokens over sampled active time, which is lower than
  the engine's own decode figure (one 220-token request: monitor 27.0, engine 40.9). The engine figure
  is shown separately as "last completed".
- Requests shorter than two fleet samples (about 0.8 s) may never produce a fleet rate.
- BASALT's `/metrics` and `/api/logs` are not used.
