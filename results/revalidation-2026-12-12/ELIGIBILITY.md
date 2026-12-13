# Eligibility, provenance and counting rules — 122-task qualification scorecard

ELIGIBLE when all four hold: (1) exercised the frozen suite qual-expanded-v4.jsonl; (2) used the final
28-grader revision; (3) measured a configuration under test, unmodified during the run; (4) every attempt
accounted for in the output.

EXCLUDED by rule: qf-patch-* reruns (pre-freeze suite-development checks that corrected of01/of13 grader
defects); b2-* runs made before the vector prompt shell-quoting fix (they measure the harness); any
superseded run for the same (configuration, task), which is listed in that row's superseded array.

COUNTING: a truncated response is non-acceptance even if the grader accepted the extracted answer
(grader_accepted and accepted are both recorded); completion tokens are summed over selected records
including failures, prompt tokens excluded; summed_task_wall_s is the sum of selected per-task wall times,
not end-to-end runtime, and accepted_per_hour uses it; reasoning-token figures are per run, not per task,
so they are not published.

BUDGETS: the 66 vectors ran at 4096; the authored of-block at 4096; the three general tasks carried in
block2 and the general block at 8192; the five gate tasks at 8192 for all eight configurations.

PRECEDENCE: first pass < general < of-block < block2 < gate-retest. Gate tasks always from gt-*.

UNIQUENESS: 976 rows = 8 configurations x 122 distinct task ids.
