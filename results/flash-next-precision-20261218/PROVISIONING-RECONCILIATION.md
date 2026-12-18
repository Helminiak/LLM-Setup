# Benchmark provisioning reconciliation — 2026-12-18T13:55-05:00

Status: **RESOLVED (CPU-only) — all ten approved fixtures are gradeable; no runtime was run.**

## Source and authorization

- Owner authorization recorded in #83: 10 approved non-OFEB fixtures, including five hidden-gated
  cases provisioned from the repo-documented authorized ref `origin/baseline/base-gsq-001`
  (never from `/home/joe/wt-ofeb-st1-astra`).
- Clean fixture checkout: `/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/qwen4-intel-20261218/fixture-checkout`
  at commit `7bef6bcd1a016ec36faa88d95dd237d542011f47` (origin/main at the 83-E record).
- Frozen suite subset written to `FROZEN-CASES.jsonl`; SHA-256 `31fe0fe9b1e7c75ca9ddfc27ec70670923c5c9518dde60e56a2946ef7f69bcde`.

## Verification actually executed (CPU only)

    python3 tools/campaign/provision_hidden.py --check
    # 11/11 pinned hidden files verified (pin file authenticated against origin/main 2f3127c8a00e);
    # 0 missing, 0 wrong

    python3 tools/campaign/checks/validate_eng_core.py --require-hidden
    # 20 checks passed, 0 failed

    python3 tools/campaign/selftest_checks.py
    # RESULT: PASS — all 10 graders accept the correct answer and reject the wrong one

    python3 tools/campaign/selftest_grading.py
    # RESULT: PASS — grading split, preflight coverage and populations all behave

The hidden-suite provisioning blocker logged in #83 has been reconciled. The **ten authorized
recommended cases** (five no-hidden and five hidden-gated) are gradeable. No grader was edited
and no protected OFEB holdout was read or copied.

## Frozen cases and prior incumbent signal

Ten cases (one pass per case per arm pre-registered):

| case | prior baseline evidence (2026-12-12, single pass) |
|---|---|
| eng05-fix | both incumbents PASS (28/28) |
| eng06-analyser | both incumbents PASS (11/11) |
| serialize-contract | both incumbents PASS (5/5) |
| real-03-flow42-parser | both incumbents PASS (12/12) |
| num-half-even | both incumbents FAIL (6/8) |
| real-02-flow42-validator | both incumbents FAIL (GSQ 12/13, Basalt 0/13) |
| real-04-registry-validator | both incumbents FAIL (GSQ 7/13, Basalt 10/13) |
| longctx-retrieval | mixed (GSQ FAIL, Basalt PASS) |
| eng07-numeric | unmeasured pre-test (new analytic fixture) |
| eng08-concurrency | unmeasured pre-test (new analytic fixture) |

The 2026-12-12 rows are pre-existing, single-pass evidence only and are **not** a current matched
control. A fresh matched control remains required after the lease gate is released. The 10-case
selection preserves both incumbent passes and genuine incumbent failures; selection was frozen
before any candidate run. No candidate arms were run.
