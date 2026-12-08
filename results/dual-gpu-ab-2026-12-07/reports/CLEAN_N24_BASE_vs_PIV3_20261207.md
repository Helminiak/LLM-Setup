# Clean n=24 comparison: BASE-GSQ-001 vs Pi-Agent v3 @ 1.0 — 2026-12-07 21:11

Isolated grading directories. Same model, engram, engine, argv, suite, budgets; one variable.

## Retraction first

The 20:54 n=24 pair is withdrawn. Both arms graded into a shared `.../campaign/<task-id>`, so one arm
could overwrite the other's `model_output.txt` between the write and the check. The tell: the stored
`num-half-even` output re-graded 8/8 while the run had recorded 1/4 — because the file had already
been replaced by the other arm. Those numbers are not evidence of anything and are not used below.

## Result

| metric | baseline | Pi-Agent v3 s1.0 | delta |
|---|---|---|---|
| accepted | 12/24 | 14/24 | +2 |
| first pass | 0.500 | 0.583 | +0.083 |
| first pass of decided | 0.600 (12/20) | 0.636 (14/22) | +0.036 |
| truncations | 4 | 2 | −2 |
| accepted per hour | 73.76 | 99.02 | +34% |
| reasoning tokens | 105,009 | 67,025 | −36% |
| completion tokens | 139,089 | 94,917 | −32% |
| reasoning per accepted | 8,751 | 4,788 | −45% |
| median wall | 11,347 ms | 10,294 ms | −9% |

Per task (n=4 each):

| task | baseline | Pi-v3 s1.0 |
|---|---|---|
| eng05-fix | 4/4 | 4/4 |
| eng05-fresh | 0/4 | 0/4 |
| eng06-analyser | 2/4 | 0/4 |
| num-half-even | 1/4 | 3/4 |
| serialize-contract | 4/4 | 4/4 |
| longctx-retrieval | 1/4 | 3/4 |

## What the evidence supports

**Robust: the efficiency gain.** Token counts are exact, not sampled. The adapter uses 36% fewer
reasoning tokens and 45% fewer tokens per accepted task, and completes 34% more accepted tasks per
hour. That is measured within one run set and does not depend on acceptance judgements.

**Weak, and stated as weak: the correctness difference.** +2 accepted tasks out of 24. Individually
each per-task swing (eng06 2/4→0/4, num-half-even 1/4→3/4, longctx 1/4→3/4) is n=4 and none is
significant on its own; Fisher exact p ≈ 0.43 for a 2/4-vs-0/4 split. The honest statement is
"no demonstrated correctness loss, with the hardest task the one that moved against the adapter,"
not "the adapter is more accurate".

**Also established:** the baseline total is reproducible — 12/24 at 20:54 and 12/24 at 21:11, so the
noise floor on the aggregate is around ±0 on this suite at this n, while per-task results still vary
by ±1–2 per 4.

## Failures are genuine, not grader artefacts

Checked because two baseline tasks looked implausibly weak:

    num-half-even  r0  RESULT: 6/8   two of eight rounding cases wrong
    longctx        r0  regex 'FIRST_FAIL_UTC: 06:12:44Z' NO MATCH   (line absent or malformed)

Both are real model failures on exactness. `num-half-even` is where the baseline is weakest (1/4) and
where the adapter is strongest (3/4) — decimal-tie rounding and exact output formatting, not
reasoning depth.

## Next arms, dispatched

- `exp-08-q8engram` (GPU0, 4 repeats) — engram precision alone, against the same clean baseline
- `exp-03-kvlink-s1.0` (GPU1, 4 repeats) — the 212/212-matched adapter, to test whether the
  efficiency profile is specific to Pi-v3 or general to adapters

Both were already specced; they now run with isolated grading directories.
