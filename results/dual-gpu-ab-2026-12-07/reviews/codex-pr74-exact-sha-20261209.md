# PR #74 exact-SHA review — 2026-12-09
Checkpoint: codex-pr74-exact-sha-20261209-3ba2d68

**APPROVE** for merge at `3ba2d68d1110af7e644ac4dd934144eacc1175be`.

Reviewed committed blobs using `git show 3ba2d68:path`; no working-tree code used.

1. The diagnosed defect is fixed in the five-selftest execution path: checkout-local suite, runner, graders, references, compare tool and versioned lifecycle fixture; isolated temporary artifacts/results/workspaces replace deployment/scratch dependencies. Canonical grader verification remains enforced. **Repository-wide, absolute references remain** in unchanged build_suite/build_specs/autodispatch, release/postrun/resource scripts and real-03/real-04/real-eng suites; build_suite still emits deployment/scratch paths. checkrun’s deployment reference is historical documentation. These pre-existing limitations do not invalidate this harness fix; this is not complete campaign portability.

2. Reverting path resolution fails the relocated pipeline regression; not necessarily every selftest. `accepted count is 2 (both eng05)` requires `summary.accepted == 2`; `only both ENG05 references accepted` pins IDs eng05-fix/eng05-fresh. Six graded rows and zero infra_invalid/unchecked additionally prevent zero acceptance from passing. Concurrency requires 12 accepted good-arm attempts. Locally, identical correct numeric code passed the checkout grader and became infra_invalid through the old deployment path.

3. Yes: transport is errors; infra_invalid and unchecked are separate; accepted/rejected are graded verdicts; truncation is orthogonal. First-pass uses nontruncated graded rows, truncation rate all graded rows, token cost graded rows. The fixed seven-row oracle pins these populations and 2 accepted/hour over 3600 seconds. Production passes the entire timed loop, including grading/retries, invalid/transport delays and teardown—not a graded-only window. Preflight/startup/health precede that timer.

4. No merge-blocking circularity found. Deterministic answers traverse HTTP, real runner, canonical digest-verified graders and pinned hidden suites. Positive and negative controls exercise actual verdicts; the lifecycle stand-in supplies answers, never grader results. Reading output records verifies them; fabricated compare records test ranking/exclusion only. These tests establish harness behavior, not model quality.

Validation: committed grading selftest PASS locally; socket/systemd matrix not rerun. Five live passes across three environments are operator/integrator-reported; committed older sandbox logs include permission failures.

Destination append BLOCKED: requested linked worktree is read-only. GitHub NOT PUBLISHED: comment tool requires approval, unavailable under approval policy never.
