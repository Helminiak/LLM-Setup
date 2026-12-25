# Methodology

## Setup (measured)
- Hardware: 2 × NVIDIA GeForce RTX 5090 (driver 595.112.07), one inference engine process per GPU.
- Engine: Basalt, build `d7f166a2`. Flags in effect for both engines: `--spec 8`, `--kv int8`, `--max-context 131072`, `--max-running 2` (2 slots per GPU, 4 total), `--grammar on`, `--relaxed-drafting 0.5`, `--prompt-cache 24`.
- Model: Qwen4-35B-A3B, NVFP4 `.basalt` file. SHA-256 recorded in the model folder's `SHA256SUMS`: `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` (copied from that file; **not re-hashed** during this run).
- Agent framework: Hermes Agent v1.1.1 using its Kanban board. A worker is a Hermes profile: instructions file + config (model endpoint, turn budget, toolsets).
- Staging: 4 throw-away workers cloned from the two production workers (two per GPU) and one separate staging board. They share the same 2 slots per GPU as production; the production board was idle during the run, and the harness paused if any production card became ready/running.

## What a "card" is
One short engineering task given to a worker as a Kanban card with its own empty or seeded working directory. The worker works with terminal + file tools only (no network, no paid models). The card ends when the worker completes it or fails (crash, turn budget exhausted, timeout).

## Task set (described by type only; tasks and answers are not published)
- 14 tuning tasks: coding 3, debugging 3, code review 2, tool use 3, long-file reading 2, hard reasoning 1.
- 6 locked tasks (never used for tuning; used once at the end): coding 1, debugging 1, review 1, tool use 1, long-file 1, reasoning 1.
- Every task has an answer a script can check (hidden test cases, exact answer match, or a keyword rubric for review tasks that gives partial credit).
- Some tasks mirror failure modes seen on real cards: running out of turns, overflowing context on very large single-line files, performance rewrites.
- A first version of the set was too easy (41.5 of 42 correct on the first pass), so it was made harder **before any tuning**. Two checker bugs were found and fixed during baselining (one false-zero from an import path, one runaway random test); all baseline cards were re-scored with the fixed checkers. Later, one tuning task was found to have a visible test that contradicted its own spec (workers that followed the test failed the hidden check); the visible test was corrected, every card run on the old version was excluded from all comparisons, and the unchanged version was re-run on the corrected task.

## Scoring (in this order)
1. Correct answers: sum of per-card scores (0–1) from the checker script.
2. Failures: cards that did not finish as "completed" (crash, turn budget, timeout).
3. Correct cards per hour: only compared between runs with the same number of busy slots, because slots on one GPU share its power and bandwidth.
4. Tokens: output and input tokens as recorded by the worker's own session record.

## How much scores vary by chance
See `results/round-00-baseline.json` and README. Two identical passes over all 14 tuning tasks on all 4 workers (112 cards) are the estimate: correctness differed by 1 card out of 52 between passes, and per-task seconds differed by a paired ratio of 1.17 (band 1.10–1.25) between passes, partly because a different number of slots was busy (2.6 vs 3.8). Per-task output tokens differed by a paired ratio of 0.92 (band 0.83–1.02). Changes smaller than these bands are treated as chance. Screening on 7 tasks once cannot see a quality change smaller than a few cards.

## Known limits
- Cards here take about 15 s to 11 min; the real production cards that fail are far longer and more complex. This benchmark is a proxy and is near its quality ceiling (about 99% for the unchanged version), so quality gains are hard to see; speed and token changes are easier to see.
- Checkers are scripts written by the same author as the tasks; a checker bug can look like a model failure (two were found and fixed).
- Speed depends on how many slots are busy and on speculative-decoding acceptance, which varies with the content.
- Anything not measured is marked "not measured".

## Run notes
- Order: baseline (2 passes) → round 1 (8 ideas, 7 hardest tuning tasks × 2 reps, best 2 confirmed on all 14 × both GPUs) → round 2 (6 ideas on top of the round-1 winner, best 2 confirmed × 2 reps) → round 3 (5 ideas × 2 reps) → locked check with GPUs swapped → 30-minute soak.
- A locked-check phase was aborted by an automatic alert about an unusually long card in the old version (12+ minutes); the phase was rerun from scratch and the aborted cards were excluded.
- "Chance floor" = the same statistic computed between two identical baseline passes (paired per-task ratios, 95% band).
- Stop: after 3 rounds, on the clock (see README).
