# Engine service lifecycle

Declarative, version-controlled service units for the inference engines on 5090FE, replacing
one-off `systemd-run` invocations that could not survive a restart.

## Why

Basalt was previously launched with `systemd-run --user`, which creates a **transient** unit. A
`systemctl --user restart` of a transient unit recreates it without the original `MemoryMax`,
`WorkingDirectory` or `Environment=`, so the engine came back with a 4 GiB-class default budget,
failed its own model check ("no model passed its checks"), and left GPU0 with nothing serving.
A persistent unit keeps every property across `restart`, which is what makes rollback safe.

## Basalt (GPU0, `:19297`)

    configs/engines/manage.sh install     # install the unit, start, verify health
    configs/engines/manage.sh restart     # restart, wait for "loaded": true
    configs/engines/manage.sh status      # unit state, health, port owner, config/engine hashes
    configs/engines/manage.sh stop        # stop, then prove the port is released
    configs/engines/manage.sh uninstall   # stop and remove the unit only

Properties preserved by the unit: executable path, complete argv (via `--config`), working
directory, `CUDA_VISIBLE_DEVICES=0`, `MemoryMax`/`MemorySwapMax` 48 GiB, `LimitMEMLOCK=infinity`,
`Restart=on-failure` bounded by `StartLimitIntervalSec=300` / `StartLimitBurst=3` (three starts
per five minutes including the initial start, i.e. at most two automatic retries, rather than
retrying forever), `TimeoutStopSec=90`, and a
180-second health wait on start.

## What the manager refuses to assume

- **A failed port probe is a failure, not "free".** `ss` errors are errors; `stop` exits non-zero if
  it cannot prove `:19297` was released.
- **Health is parsed, not grepped.** HTTP 200, JSON body, `model == qwen4-35b-a3b`,
  `loaded == true`, and the listener's PID must equal the unit's `MainPID`, so an unrelated
  listener cannot be reported as this unit being healthy.
- **`install` will not start a second engine.** If anything else owns the port it refuses;
  if this unit is already active it refreshes the unit file and says so rather than restarting
  implicitly.
- **`restart` refuses a stale unit.** If the installed unit differs from the repository copy it
  stops and asks for `install`, instead of restarting into old settings.

The 48 GiB cgroup ceiling is not arbitrary: the 35B NVFP4 pack plus its PLE working set does not
load inside a small budget — a 4 GiB limit OOM-kills it mid-load.

## Effective settings are read back, never assumed

The engine prints its own effective configuration on every start, including lossy flags:

    [server] qwen4-35b-a3b  prefill=auto ple-io=direct relaxed-drafting=0.5 ... kv=int8 ctx=524288
    [server] warning: lossy flags enabled, these flags will affect the accuracy of the served model
    [server] warning: --relaxed-drafting 0.5 accepts draft tokens the model would not pick

`journalctl --user -u basalt-gpu0 -o cat | grep relaxed-drafting` is therefore the receipt that a
setting was actually applied, rather than ignored by the runtime or overridden by the config file.
When the key is absent from `basalt-gpu0.json`, the line omits `relaxed-drafting` and the lossy
warning disappears — that absence is the evidence for the exact-sampling arm.

## Rollback

`/home/joe/engines/basalt-gpu0.json.bak-20261208` is the pre-experiment configuration
(sha256 `2ca51927622690bd778d8a0689393f7703a5b1f9af95ed07384dce4e80b5552b`). Restoring it and
running `manage.sh restart` returns the engine to the state it was in at the start of the
2026-12-08 session.
