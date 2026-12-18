# Handover / lease reconciliation — 2026-12-18T13:55-05:00

Status: **BLOCKED — no lane mutation, no model load, no benchmark requests.**

## Authority

Owner directive: https://github.com/Helminiak/LLM-Setup/issues/36#issuecomment-7828665985
(read at 2026-12-18T13:47-05:00; 10573 chars).

The directive requires an authorized idle boundary, an exclusive coordinated two-GPU lease,
a verified rollback snapshot and restoration of both normal Qwen4 lanes. It also explicitly says
not to bypass guards, not to interrupt active engineering tasks, and to preserve existing SOP
attempt limits and owner gates.

## Current lane state (read-only)

- GPU0: `basalt-gpu0.service` active, `basalt` PID 3221963, 23,388 MiB on GPU0, endpoint :19297
  (guard :19097). 0% util and 0/24 processing slots at the preflight sample.
- GPU1: `gsq-iq3s-262144.service` active, `llama-server` PID 1055530, 25,082 MiB on GPU1,
  endpoint :18999 (guard :19098). 0% util and idle slot at the preflight sample.
- Both resident services are the current engineering lanes; stopping them is a lane mutation
  requiring the authority below. Active LCA/other engineering work was not interrupted.

## Blocker 1 — handover guard refuses (rc=1)

Command (from `/home/joe/LLM-Setup`):

    /home/joe/engines/llmsetup-main/configs/baselines/BASE-GSQ-001/handover-guard.sh check

Output:

    REFUSED: release record is not sufficient authority
      - accepted_at is 257.9 h old, beyond the 24.0 h limit
      - acceptance is older than 24.0 h
      - lane :18999 is still held by the qualification unit
        (0::/user.slice/user-1000.slice/user@1000.service/app.slice/gsq-iq3s-262144.service)
      - gsq-iq3s-262144.service is 'active', not inactive
      - gsq-iq3s-262144.service still has MainPID 1055530
    rc=1

`/home/joe/.local/state/qwenguard/HANDOVER.json` is the 2026-12-07 record
(accepted_at 2026-12-07T20:00:26-0500, sha256 4d0c7b55… acceptance). It is stale under the
guard's 24 h rule. A fresh record cannot be created by this supervisor: it requires a new
owner-authorized release, a fresh ACCEPTED post-run acceptance and the exact lane release.

## Blocker 2 — no supported current dual-GPU lease

`/home/joe/bin/gpu1-lane-take.sh` and `gpu1-lane-restore.sh` hardcode:

    PROD_UNIT=gsq-lane-gpu1-mtp002.service
    PROD_PORT=18999

The actual production unit is:

    gsq-iq3s-262144.service   loaded/active/MainPID 1055530   :18999

`gsq-lane-gpu1-mtp002.service` is loaded/inactive/MainPID 0. The installed helper therefore fails
closed on the current state (`GPU1 holds ~25109 MiB but gsq-lane-gpu1-mtp002.service is
'inactive' — unknown resident, not taking the lane`). The owner had already recorded this as
"explicit paired helper live repair approval pending" (#83 17:40Z comment); no live edit or
bypass was made.

Furthermore, the existing runner (`tools/campaign/runner.py`) hardcodes `--device CUDA0` and
`--split-mode none` for its server mode; the historical Flash-Next lane is one logical worker
across both GPUs using `--device CUDA0,CUDA1 --split-mode layer --tensor-split 1,1`. A valid
dual-GPU launch/route is not supplied by the current supported helper path.

## Exact safe owner decision required

One of:

1. Provide/authorize a fresh owner-signed `owner_authorized_release` record at
   `/home/joe/.local/state/qwenguard/HANDOVER.json` (mode 0600, non-symlink, accepted_at <24 h,
   current baseline manifest hash and secure ACCEPTED evidence path) plus a supported release of
   the two production lanes, and authorize the dual-GPU lease mechanism for this comparison; or
2. Explicitly authorize the narrowly scoped, reviewed redirect of the actual production-unit
   bindings (`gsq-iq3s-262144.service`, with a dual-GPU extension) and the fresh release record
   needed for this one bounded iteration; or
3. Keep the comparison blocked and retain this cold-standby preservation record only.

No GPU guard, service unit, model server or installed script was modified.

## Lane restoration requirement (already planned)

After any authorized comparison, restore exactly:

- GPU0: `basalt-gpu0.service` (config sha `185e6d01…`, binary sha `4362ea9a…`)
- GPU1: `gsq-iq3s-262144.service` (unit sha `036b34b4…`, binary sha `3c95726a…`)

and verify endpoints, model identity, context/KV, tool smoke and health before releasing the lease.
