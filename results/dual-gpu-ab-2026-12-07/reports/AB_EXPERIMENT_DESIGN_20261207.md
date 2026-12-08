# Experiment design: how to actually separate the two configurations

Today's results cannot rank the models. This is the design that would, written so it can be executed
without re-deriving anything.

## Why today's data is insufficient

1. **One draw per case.** At `temp 1.0` with no seed on either lane, the same model and config gave
   4/4, then 0/4, then 4/4 five times on one assertion set (`SAMPLING_VARIANCE_20261207.md`).
2. **Three engineering tasks, all passed by both.** A test that everything passes has no
   discriminating power. Ceiling effects cannot rank.
3. **Concurrent execution confounds timing.** GPU0 and GPU1 ran worker cards simultaneously, so
   wall-clock differences mix model speed with host contention.

## The design

### A. Determinism first

Run each configuration twice — once as configured (`temp 1.0`) and once at `temp 0.0` with
`seed 1234` — and report them as **separate populations**, never pooled.

- `temp 0` answers "what can this model do when it is not gambling?" — best for capability.
- `temp 1.0` answers "how does it behave in the operating mode the fleet actually uses?" — best for
  reliability.

Quoting one number that mixes them is how a report ends up unfalsifiable.

### B. Task set with headroom

Three tasks at 100 % is a ceiling. Needed:

| task class | why | count |
|---|---|---|
| already-passed tasks (ENG01–03) | measure **reliability**, not capability | 3 × 10 reps |
| harder variants (ENG04 exact-integer, plus 3 more) | find where they diverge | 4 × 5 reps |
| tasks that defeat both | calibrate the difficulty curve | 2 × 3 reps |

Calibration matters: if every task is passed, the tasks are wrong, not the models tied.

### C. Scoring

Per configuration, report:

- **pass rate per task with a confidence interval**, not a count. `5/5` and `10/10` are different
  evidence; `5/5` has a 95 % lower bound near 55 %.
- **median generation tokens per accepted task** (never a single sample: observed spread was 3.1×).
- **accepted tasks per GPU-hour**, measured with **one lane at a time** so host contention is not
  attributed to the model.
- **variance of cost**: a model whose cost is stable is more useful for capacity planning even at
  equal accuracy.

### D. Ordering

Alternate A/B/A/B within one session so thermal and host conditions are shared:

```
for task in tasks:
    for rep in 1..n:
        run A; run B        # 30 s gap, idle between
```

Never run all of A then all of B — that attributes any drift to the model.

## Sample-size arithmetic

To detect a 10-percentage-point difference in pass rate at 80 % power, α=0.05, roughly **n≈150
trials per arm** are needed near p≈0.5, or fewer if the tasks are harder and the rates are near 0.3
or 0.8. Ten reps on five tasks (50 trials) will only detect differences of ~25 points. That is worth
stating up front so a null result at n=50 is not over-read.

For a token-cost comparison the requirement is far lighter: 10 reps per task gives a usable median
and interquartile range.

## What to do with a null result

If both configurations pass everything again at n=10 with headroom tasks, the correct conclusion is
**"indistinguishable, choose on operational grounds"** — VRAM headroom (IQ3_XXS saves 1,026 MiB),
lane availability, throughput under concurrency (GPU1 showed a higher decode median: 203 vs 163 t/s
in the concurrent endurance window). That is a legitimate engineering answer and better than
inventing a ranking.

## Minimum viable version, if time is short

1. ENG04 on both, 5 reps, `temp 1.0` (the discriminating task already exists and is validated).
2. ENG01 on both, 5 reps, `temp 1.0` (reliability of a task both pass).
3. Report pass rate with intervals and median tokens per accepted task.

That is 20 runs, roughly 2–3 hours at the observed task durations, and it would move the answer from
"one draw each" to something quotable.
