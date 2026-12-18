# Flash-Next precision fallback — preservation + prepared comparison (2026-12-18)

**Overall status: PRESERVED / PREPARED; EXECUTION BLOCKED (no new model results).**

Authority: https://github.com/Helminiak/LLM-Setup/issues/36#issuecomment-7828665985

## What is done

- **Cold-standby reference verified and recorded** in `COLD-STANDBY-MANIFEST.json`:
  - Historical Healed shard pair SHA-256:
    `12f425436e2965b58f5e4232fe1e4bae79c0cd9f7ca9adf313ab8d2ebf8fe656` and
    `cef21468d17a39f653914361eca9f8f7ec55ec2d8b02f364c808608c17b51e71`
    (re-hashed from `/mnt/llm/model-candidates/gsq-copy`; the original working copy also matches).
  - Projector SHA-256 `b1a82259702816a5330d7bd7607cd9676b11780e79ff7348c21103ff3ce49bd0`.
  - Historical llama.cpp b11850 binary SHA-256 `559fa3816e39bd91569a132d58ff43f3ab7ef84686078caa10df5f137c30fc1c`.
  - Historical launchers, manifests, recovery unit, profile, rollback command and benchmark references recorded.
  - **Integrity caveat found:** the historical `load-coder-mtp-250k.sh`/`mtp-operating-status.json`
    paths point to `work/cleyesode-mtp/...-00001-of-00002.gguf`, which is absent; the verified
    existing original path is `work/cleyesode-mtp-trunk20261019/...-00001-of-00002.gguf`. The
    recovery unit uses the absent path and must not be started until corrected.
- **Benchmark provisioning reconciled** in `PROVISIONING-RECONCILIATION.md`: 11/11 pinned hidden
  files verified against the authorized ref, 20/20 validation checks, all grader selftests PASS.
- **Ten approved cases frozen** in `FROZEN-CASES.json` / `FROZEN-CASES.jsonl`
  (suite SHA-256 `31fe0fe9b1e7c75ca9ddfc27ec70670923c5c9518dde60e56a2946ef7f69bcde`).
  Both incumbent failures and incumbent passes are included; prior outcomes are labelled as
  pre-existing single-pass evidence only.
- **One-pass design pre-registered** in `PRE-REGISTRATION.json` (accuracy/complementary
  capability/scope/completion first; no speed-weighted ranking; one complete iteration per case
  per arm; abort/rollback conditions).
- **Per-task result file** `PER-TASK-RESULTS.json` records `NOT_RUN` for every row. No results are
  fabricated; zero model requests were issued.

## What blocks execution

`HANDOVER-RECONCILIATION.md` records the exact evidence:

1. `handover-guard.sh check` exits 1: the owner release record is 257.9 h old (>24 h) and the
   production `gsq-iq3s-262144.service` is still active on :18999 (MainPID 1055530).
2. The only installed single-lane helper hardcodes the retired
   `gsq-lane-gpu1-mtp002.service`, which is inactive; its take script fails closed on current state.
3. The existing runner supports only single-GPU `--device CUDA0 --split-mode none`; Flash-Next
   requires one logical worker across both GPUs (`--device CUDA0,CUDA1 --split-mode layer
   --tensor-split 1,1`).
4. An idle instant (0% util, 0 processing slots) is not an authorized idle boundary; no exclusive
   two-GPU lease exists.

No guard, lane, service, model server or active engineering task was touched. Owner action needed:
provide the fresh authorized release record plus a supported dual-GPU lease path (or explicitly
authorize the narrowly scoped production-unit rebind and fresh record), as detailed in
`HANDOVER-RECONCILIATION.md`.

## If/when unblocked

Run at an authorized idle boundary with exclusive dual-GPU lease, verify exact hashes/argv/context/KV,
run the one-pass controls and candidate on the frozen 10 cases, publish actual per-task results,
record Hindsight, and restore `basalt-gpu0.service` (GPU0) and `gsq-iq3s-262144.service` (GPU1)
with exact endpoint/hash/tool/health verification. One pass is SCREENED, NOT QUALIFIED.
