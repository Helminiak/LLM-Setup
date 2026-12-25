# Basalt swarm optimizer — 2026-12-25

**Status: in progress (draft). Round 1 done.** This folder records a parallel improvement loop on a local 4-slot coding-agent swarm (2 × RTX 5090, Basalt engine `d7f166a2`, Qwen4-35B-A3B NVFP4, 2 slots per GPU). Four changes are tested at once in a staging copy; winners are kept and combined; production is not touched.

## Baseline (unchanged version)
See `results/round-00-baseline.json`. One task had a defective visible test (it contradicted its own spec); its first 28 cards across all runs were invalidated and it was re-baselined, so each pass below has 52 valid cards (13 tasks × 4 workers) plus 8 re-baseline cards of the corrected task in the all-passes row.

| Measure | Pass 1 (52 cards) | Pass 2 (52 cards) | All baseline (112 cards) |
|---|---|---|---|
| Correct | 51 (98.1%) | 52 (100%) | 111 (99.1%) |
| Failed cards (did not end "completed") | 0 | 1 | 1 |
| Mean seconds per card | 35.7 | 41.7 | 38.1 |
| Mean busy staging slots at card start | 2.6 | 3.8 | 3.2 |
| Mean output tokens per card | 8,640 | 7,919 | 8,298 |

Reading: the unchanged version already scores about 99%, so there is almost no room for quality gains on this task set; changes are judged on tokens, speed and failures at equal quality. Two identical passes differ by 1 card in correctness and by about 17% in mean seconds (paired per-task ratio 1.17, band 1.10–1.25), mostly because a different number of slots was busy. Speed is only comparable between runs with the same number of busy slots.

## Rounds
### Round 1 — 8 single-change ideas, best 2 confirmed on all 14 tasks × both GPUs
Quality is at its ceiling for this task set (baseline about 98% after one task fix, see METHODOLOGY), so changes are judged mainly on tokens and speed at equal quality.

| Idea (one change each) | Correct vs base | Kept? | Why |
|---|---|---|---|
| Reasoning effort = low | 41/42 (base 98%) | **Kept (tokens)** | Output tokens per task −29% (band 0.59–0.86; chance floor 0.92); seconds not clearly better |
| Turn budget 28 → 40 | 42/42 | Dropped | +1 card is within chance; speed band overlaps chance |
| Self-check step before completing | 13/14 | Dropped | No measurable change |
| Card template: deliverable first | 12/14 | Dropped | Not confirmed on all 14 tasks |
| Terse output instruction | 12/14 | Dropped | Tokens −41% on 6 tasks, score −0.8 cards (within chance), not confirmed |
| Sampling temp 0.3 / top-p 0.9 | 12/14, 1 failure | Dropped | No clear gain |
| Write deliverable early | 13/14, 1 failure | Dropped | Slowest idea (one card 12.5 min) |
| Retry wording | 13/14 | Dropped | No measurable change |

### Round 2 — six small changes on top of "reasoning effort low"
All six scored 14/14 on the screening pass (quality ceiling). The top two by correct cards per busy-slot-hour (turn-budget instruction, terse output) were confirmed on all 14 tasks × both GPUs × 2 reps (56 cards each): 55/56 and 55.5/56 — no gain over the best so far; terse output saved tokens (ratio 0.83, band 0.71–0.98) but sat on the edge of the chance floor, so it was re-tested.

### Round 3 — five small changes, 14 tasks × 2 reps each
| Idea (on top of reasoning-low) | Correct | Kept? | Why |
|---|---|---|---|
| Terse-output instruction (re-test) | 28/28 (pooled with round 2: 83.5/84) | **Kept** | Pooled tokens −22% vs reasoning-low alone (band 0.65–0.93), −44% vs unchanged; quality equal |
| Deliverable-first card template | 27/28 | Dropped | No clear gain |
| Turn budget 34 | 27/28 | Dropped | Slower (seconds ×1.8) |
| Retry wording | 28/28 | Dropped | Slower, more tokens |
| Sampling temp 0.6 | 28/28, 1 failure | Dropped | Ran at too few busy slots to compare speed; no token gain |

Stop reason and final numbers: added when the final checks finish.

## What worked / what did not
Not measured yet.

## Recommendation
Not measured yet.

See `METHODOLOGY.md` for hardware, scoring, chance and limits.
