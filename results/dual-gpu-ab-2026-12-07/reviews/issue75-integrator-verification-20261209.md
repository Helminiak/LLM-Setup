# Issue #75 — integrator verification (this host, sockets and user bus available)

Branch `fix/campaign-portability-issue75`, commit `f44f222`, then this verification commit.

## What was run here that Codex could not run

Codex's sandbox denied socket creation (EPERM) and the user session bus (EPERM), so it reported
pipeline, concurrency, lifecycle and the HTTP round trip as PARTIAL. On this host:

    provision_hidden.py   11/11 verified; 5 written from origin/baseline/base-gsq-001
    grading               PASS
    checks                PASS
    pipeline              PASS
    concurrency           PASS
    lifecycle             PASS
    portability           PASS
    validate_eng_core.py --require-hidden   20 checks passed, 0 failed

## Source-level portability, checked directly rather than inferred

- `grep -rn "/home/joe/LLM-Setup" tools/campaign/` -> **no matches**
- `grep -rn "cache/scratch" tools/campaign/` -> **no matches**
- all 33 committed specs carry `CAMPAIGN_ROOT`-style variables
- `build_specs.py` regenerated 24 arms into `tools/campaign/specs/`; the regenerated files contain
  **zero** `/home/joe` paths

## A real defect this pass surfaced

Regenerating the specs changed exactly one line in each of 24 files: `rollback.manifest_sha256`.
The committed specs carried `7360c812…`; `sha256sum configs/baselines/BASE-GSQ-001/manifest.json`
is `2da94260fbb2a3d8d8c583bd69a1a8f83d1149682919fb75aabad6a43087fca7`, and the builder computes that
value. The baseline manifest last changed in `55d05e9` (`cycle-2 review fixes`), after those specs were
generated.

So every committed arm's rollback record pointed at a baseline manifest hash that no longer exists. The
regenerated specs are committed with this verification, which restores the rollback binding.

Nothing else in the 24 specs changed, which also shows the builder is deterministic.
