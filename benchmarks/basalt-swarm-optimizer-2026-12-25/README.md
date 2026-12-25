# Basalt swarm optimizer — 2026-12-25

**Status: in progress (draft).** This folder records a parallel improvement loop on a local 4-slot coding-agent swarm (2 × RTX 5090, Basalt engine `d7f166a2`, Qwen4-35B-A3B NVFP4, 2 slots per GPU). Four changes are tested at once in a staging copy; winners are kept and combined; production is not touched.

## Baseline (unchanged version, 112 cards)
See `results/round-00-baseline.json`. Numbers are filled in by `results/summary.json`.

| Measure | Pass 1 (56 cards) | Pass 2 (56 cards) |
|---|---|---|
| Correct | 54 / 56 (96.4%) | 53 / 56 (94.6%) |
| Failed cards | 0 | 1 |
| Mean seconds per card | 37.8 | 49.4 |
| Mean busy staging slots at card start | 2.7 | 3.8 |
| Mean output tokens per card | 10,079 | 11,141 |

Reading: the unchanged version already scores about 95%, so the room for quality gains on this task set is small. The two passes differ by 1 card in correctness and by about 30% in speed with identical settings, so smaller differences than that are chance. Speed is only comparable between runs with the same number of busy slots.

## Rounds
(Added as each round finishes.)

## What worked / what did not
Not measured yet.

## Recommendation
Not measured yet.

See `METHODOLOGY.md` for hardware, scoring, chance and limits.
