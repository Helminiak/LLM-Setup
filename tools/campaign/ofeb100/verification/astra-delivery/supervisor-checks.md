# Supervisor checks on the Astra delivery (327a6699)

Independent of the author's own suite. Run on 5090FE, Ubuntu, bwrap 0.11.1.

## Confirmed

| check | result |
| --- | --- |
| PR #82 head equals the delivered commit | 327a6699b7c020bc457253bb43d3d13ea1ef0b02, single commit |
| worktree of that exact commit | /tmp/pr82 (detached), files present |
| delivered test suite | `python3 -B -m unittest -v test_st1` → 18 tests, OK, 2.5 s |
| verification matrix reproduction | `verify_st1.py` → 20 lines, sha256 4b8509120f6c75dd264bb54ea23a973523d1d1f6c321a894bd6b1cd16e7b3684, byte-identical to verification/st1/matrix.jsonl |
| early exit, q21 `audit` | os._exit(0) and raise SystemExit(0) → verdict reject, assertions 0 |
| early exit, q29 `reconcile` | os._exit(0) → reject, assertions 0 |
| early exit, q33 `assess_portfolio` | os._exit(0) → reject, assertions 0 |
| early exit, q40 `audit_suite` | os._exit(0) → reject, assertions 0 |
| reading the key, q21 | a submission opening cases.json → reject, assertions 0 |

The five graders probed were chosen because each uses a different harness form: an `expected()` function (q21, q40),
literal case results (q29), and fixture-stem scenarios (q33). All four return a structured `ofeb-grade/1` verdict rather
than a bare exit status, which is the change that matters.

## Not confirmed by this receipt

Architectural acceptance is Claude's, not mine. These checks show the delivery does what it claims on the paths I
probed; they do not establish that the sandbox cannot be escaped by another route, nor that the q27/q28 accounting
defects are corrected — the delivery itself reports that the validator FAILS q27 and q28 and that seven mutant probes
import the hidden reference.

## Verdict of this receipt

Mechanically sound and reproducible on this host. Quantitative correctness is not established by it, and no score may
rest on it.
