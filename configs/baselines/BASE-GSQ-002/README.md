# BASE-GSQ-002 — proposed candidate (NOT active, NOT a baseline)

Status: **PROPOSED**. `configs/baselines/ACTIVE` still names `BASE-GSQ-001`, so nothing here is used
by the handover guard, `launch.sh`, `verify.py` or any running lane. Activating it is an owner
decision, not a supervisor one: it changes which configuration the authority gate binds to.

## What it is

The configuration qualified in the 2026-12-09 overnight campaign:

| | |
|---|---|
| foundation | `Qwen4-35B-A3B-GSQ-RCO-IQ3_S`, MTP-patched copy, sha256 `4177fa74…` (Hub current) |
| adapter | Pi-Agent v3.0 LoRA F16, sha256 `a5f6a4c7…`, scale 1.0 |
| engram / projector | BF16 `7acac59c…` / `93d26db1…` |
| runtime | llama.cpp `1.1.0-dev commit 72a780e`, GPU1, :18999, ctx 262144, KV f16, MTP depth 2 |
| measured | 19/24 corrected suite, 8/8 independent holdout, 5,010 tokens per accepted task, 149.4 accepted/h |

Evidence: `manifest.json` → `acceptance_evidence`, and `results/dual-gpu-ab-2026-12-07/reports/CAMPAIGN-20261209-RESULTS.md`.

## Why it exists as a proposal rather than a baseline

`BASE-GSQ-001` deliberately excludes the 2026-12-07 re-release (`4177fa74…`) and predates the Pi-Agent
adapter. Qualifying the patched head means the authority gate has to bind to a *different* pair of
lane units than the ones 001 names (`qwen4-lane-gpu0-nvme.service`, `gsq-iq3s-262144.service`), which
the M12 reconfiguration replaced with `basalt-gpu0.service` and `gsq-lane-gpu1-pi-v3.service`. A
supervisor re-pointing that gate at a configuration it just qualified is self-dealing; hence a
proposal with an explicit acknowledgement step.

## What activation requires (none optional)

1. `launch.sh`, `rollback.sh` and `verify.py` for 002, hardened to the same standard as 001's
   (refuse before writing; verify the serving process, not files; never PASS on skipped hashes).
   `verify.py` reads the manifest *adjacent to itself*, so activation is a copy-and-adapt, not an
   `ACTIVE` edit: 002's manifest must also carry the fields that verifier consumes
   (`configuration`, `service`, `documented_modes`, artifact sizes, `runtime.binary`) and must verify
   the adapter's identity and scale, which 001's verifier does not look at.
2. `launch.sh` must name the same units and ports as `lanes.json` (`basalt-gpu0.service`:19297,
   `gsq-lane-gpu1-pi-v3.service`:18999); the gate now cross-checks a record's claimed unit against
   that mapping and refuses a mismatch.
3. A post-run acceptance generated **against the 002 configuration**. Note
   `tools/campaign/postrun_acceptance.py` still defaults to ports 18997/18999 and to BASE-GSQ-001's
   artifact expectations; it needs `--journal`, `--declared`, `--model-sha/--model-path`,
   `--baseline-dir` and `--outdir` (added 2026-12-09) plus a port list derived from `lanes.json`.
4. A **new** owner-authorized release record carrying `baseline_binding`
   (`baseline`, `manifest_sha256`, `lanes_sha256`). The gate now requires that field: a record
   accepted against another baseline, or a hand-edited `lanes.json`, no longer authorises anything.
5. `configs/baselines/ACTIVE` changed to `BASE-GSQ-002`, with the acknowledgement recorded in the
   owner directive or issue #36.
6. The open gates in `manifest.json` resolved or explicitly waived by the owner:
   QwenGuard routing (issue #51), engine revision, production acceptance.

## Why the guard change landed first

`tools/handover_guard.py` now reads the active baseline's `manifest.json` and `lanes.json` instead of
naming one directory and one unit tuple in code, and refuses (exit 2) if either is missing. That is
what made the gate unable to authorise *any* lane work after the M12 rename: it was not a stale
record, it was a stale binding. The change is behaviour-preserving for 001 (all 18 existing tests
pass) and adds 7 tests for the binding itself.

## The candidate is not production-accepted

The measured suite is a six-task engineering suite plus a two-task holdout. It is not a release gate,
and the campaign that produced it says so in `CAMPAIGN-20261209-RESULTS.md` §11.
