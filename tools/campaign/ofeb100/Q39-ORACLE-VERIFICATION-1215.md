# Q39 expected-oracle verification (2026-12-15)

Question: verify the q39 `grader.py` EXPECTED changes made in commit `4a68bf45bc1f13c7860e280e24085ad767501c45` against independent expected values.

Method: deterministic CPU check using a fresh from-spec implementation written in memory from `tasks/q39/spec.md` (no import of `reference.py` or `alt_correct.py`); parsed the grader's `EXPECTED` literal with `ast.literal_eval` and compared all 15 cases. Also confirmed via AST comparison that the commit changed only the `EXPECTED` assignment in `grader.py`; `reference.py`, `alt_correct.py`, `spec.md` and all framework files were untouched.

Result: **PASS — 15/15 current cases match independent expected values; 0 mismatches.**

Verified changed/added entries:
- `first_witness_wins` → witness `4`, expected `ENTER_LONG`, observed `EXIT_LONG` (first mismatch in ordered runs; match).
- `default_domain_mismatch` → witness `-3`, expected `ENTER_LONG`, observed `NONE` (first run outside rules; match).
- `no_witness_no_fault` → NO_DIVERGENCE sentinel `-1/NONE/NONE` (all runs agree after updated fixture; match).
- `boundary_outside_lower` → NO_DIVERGENCE sentinel `-1/NONE/NONE` (input -1 falls to default and agrees; match).
- `empty_observed_runs_marker_zero` → NO_DIVERGENCE sentinel (empty observed runs with self_tests_passed=0; match).
- `last_rule_upper_plus_one_uses_default` → NO_DIVERGENCE sentinel (input 6 falls to default and agrees; match).

Evidence: `dispute-packet-1215-EVIDENCE.json` (`q39_oracle_verification`), full per-case independent/grader outputs in that object. This verification is not an independent acceptance verdict; q39's first-line review remains RETURN_WITH_CORRECTION with 3 findings.
