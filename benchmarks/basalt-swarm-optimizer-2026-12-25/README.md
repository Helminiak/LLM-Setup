# Basalt swarm optimizer — 2026-12-25

**Status: finished in staging; release prepared but NOT applied to production (waiting for the owner).** This folder records a parallel improvement loop on a local 4-slot coding-agent swarm (2 × RTX 5090, Basalt engine `d7f166a2`, Qwen4-35B-A3B NVFP4, 2 slots per GPU). Four changes are tested at once in a staging copy; winners are kept and combined; production is not touched.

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

### Final checks (staging only)
- **Locked tasks** (6 task types, never used for tuning; 3 reps per worker): old version on 2 workers, new on 2, then GPUs swapped — 72 cards each.
- **Soak**: new version on all 4 slots for 34.6 minutes.

## Before / after

| Measure | Old (unchanged) | New (reasoning low + terse line) |
|---|---|---|
| Correct, tuning tasks (14 types) | 111 / 112 (99.1%) | 83.5 / 84 (99.4%) |
| Correct, locked tasks (72 cards each) | 70.75 / 72 (98.3%) | 69.5 / 72 (96.5%) |
| Cards not ending "completed", locked | 0 | 0 |
| Mean seconds per card, locked | 31.1 | 19.3 (−38%) |
| Median seconds per card, tuning, ≥3 busy slots | 23.4 | 17.6 |
| Mean output tokens per card, locked | 8,063 | 3,806 (−53%) |
| Mean input tokens per card, locked | 6,017 | 3,522 |
| Correct cards per busy-slot-hour, locked | 113.8 | 180.0 |
| 30-min soak, 4 slots busy | not measured | 182 cards in 34.6 min: 182/182 correct answers, 180 completed; 1 context-overflow crash and 1 turn-budget give-up; no engine restart, no GPU error |

Chance: the unchanged version differs from itself by about 17% in seconds and 8% in output tokens between two identical passes (see METHODOLOGY), and a 72-card quality difference of about ±1.1 cards is one standard deviation, so the locked quality gap (−1.25 cards) is within chance but is **not a clean tie**: the new version gave one wrong answer on a task the old version got right every time (a two-line answer format slip) and a slightly lower review-task score (10.5 vs 10.75 of 12).

## What worked
- **Reasoning effort = low**: per-task output tokens −29% at equal quality (round 1).
- **One-line terse-output instruction on top of it**: a further −22% tokens and about 25% less time at equal slot load, confirmed on both GPUs over 84 tuning cards and 72 locked cards.

## What did not
Larger turn budgets (40, 34), sampling changes (temperature 0.3, 0.6), a self-check step, deliverable-first card template, save-early, retry wording, large-file hygiene and turn-budget-awareness instructions: no quality or speed gain beyond chance (details in the round files).

## Risks / limits
- The terse rule asks for a one-sentence final summary; real cards need evidence in their reports. That is the part most likely to hurt real work and was not measured on real cards.
- The test cards take seconds to minutes; the real cards that fail are far longer. The unchanged version is already at about 99% here, so this benchmark can show speed and token savings but could not show quality gains.
- One context-overflow crash happened in the soak (the new version's cards are shorter on average, but this failure mode is not removed).
- Stopped on the clock after 3 rounds (about 3 of the 4 hours) to leave time for the locked check and the soak; the "3 flat rounds" rule was not reached.

## Recommendation
Apply the two changes to the production workers **only with a watch**: check the first 10 real cards and undo at once if two of the first five do not complete or reports lose evidence. The lighter alternative is reasoning-effort-low alone (round 1: −29% tokens at equal quality; it was not run on the locked set). Settings and undo steps: `config/final-settings.md`.

## Engine ideas (not applied; expected gains: not measured)
Speculative-decoding depth (`--spec`), prompt/conversation cache sizes, and the number of running slots per GPU are the engine knobs most related to this workload. None was changed or measured.
