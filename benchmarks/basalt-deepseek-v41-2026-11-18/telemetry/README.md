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
- **MacBook Air** identity and slots come from the registered worker endpoint. An unrecognised model
  reports unknown allocation.
- **States**: `idle`, `prefill` (prompt processing), `generating`, `loading`, `unloading`, `offline`,
  `unavailable`.
- **Rates.** A rate requires a positive counter delta on the same slot and the same task within 2.5 s.
  The first sample of a task, a stationary counter, a task change, or any stale data gives no rate.
- **Retired aliases.** `basalt-deepseek-v41` and the two `basalt-qwen38-flash-*-vision` aliases are
  excluded from the fleet view and hidden in the injected llama-swap navigation. The local sampler and
  `/_reality/tps` still report anything that is actually running.

Probe load: the local sampler (about 4 Hz) and the 5090FE fleet poll (about 2.5 Hz) both read
backend `/slots`. The fleet poll also runs `status()`, which calls `nvidia-smi` and scans `/proc`, on
each round.

## Reconciliation note: main's corrections in the merged file

Line numbers refer to `llama-swap-reality.py` at this commit.

| Main correction | Where it lives | Applied to the fleet layer as |
|---|---|---|
| `get_slots` returns `None` unless HTTP 200 with a JSON list | `get_slots()` L234–243 (L238, L241), unchanged | `backend_sample()` L472–488: the same rule, plus each row must be an object (L476) |
| `PORT_OWNER` resets slot state, `ACC`, `LAST`, `LAST_T` on PID or alias change | `sample_once()` L253–263, unchanged | `local_sample()` L536: the runtime identity includes PID and start time, so a replacement never inherits counters |
| `managed_ancestor()` bounded ancestry for wrapped servers | `ancestors()` L72, `managed_ancestor()` L84, used in `status()` L176 | `local_sample()` takes `managed_by_llama_swap` from `status()`. PR #34's inline `swap_pid in ancestors()` is not used |
| `sample_once()` extracted; a failed read clears baselines | `sample_once()` L250, failed read L272–276, expiry L302 | `publish()` L570–590: `counters` holds only identities just observed generating, so a failed read drops the baseline |
| Stale versus zero distinguished | `tps_payload()` L344 (stale gives `null`), L353 (the total sums fresh models only) | `fleet_payload()` L674: a stale or future snapshot gives `unavailable` with no models or rates |
| `_RETRACT`-style helpers | Not part of the telemetry file. `_RETRACT` / `_RETRACT_ANY` are in `bench/bench_basalt.py`, which this reconciliation does not change. PR #34's branch predates them, and none of its bench deletions were taken | n/a |

Further tightening in this build: `status()` now reads `/running` through the strict `get_running()`
(HTTP 200 and a `running` list) instead of accepting any parseable body. `mac_sample()` rejects data
rows that are not objects and no longer matches on an empty `loaded_file`.

## Validation

Re-executed here (offline, stdlib `unittest`, mocks and fixtures only; no network, GPU or live
service):

- `test_reality_basalt.py`, 52 tests:
  - main's original 22 tests, unmodified;
  - PR #34's 20 fleet acceptance tests, re-run against this merged module (its 6 detection and
    attribution tests duplicate main's and were not copied twice);
  - 10 new reconciliation tests. They cover: process replacement on the same port, failed-read
    baseline clearing, the `get_slots` acceptance rule in the fleet layer, `local_sample` inventory
    rules, strict `/running` in `status()`, Mini line validation, Mac identity handling, the endpoint
    layout, GET-only telemetry, and retired-alias injection.
- Mutation spot checks: weakening each of the following made the suite fail: the PID identity, the
  slot HTTP-200 rule (main and fleet), strict `/running`, GET-only, and Mini line validation.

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
