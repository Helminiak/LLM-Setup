# Sampling variance: a single run does not measure a model

Discovered while validating the repeat harness, and it changes how the rest of this report should be
read.

## What happened

`c3_parse_ts_ns` (frozen suite, 4 assertions) on GPU1 `gsq-iq3s-candidate`, same lane, same
configuration:

| observation | result | completion tokens | finish |
|---|---|---|---|
| earlier run | 4/4 | 8,613 | stop |
| repeat-harness run | **0/4** | 10,598 | stop |
| run 1 | 4/4 | 6,797 | stop |
| run 2 | 4/4 | 7,642 | stop |
| run 3 | 4/4 | 3,841 | stop |
| run 4 | 4/4 | 6,104 | stop |
| run 5 | 4/4 | 3,396 | stop |

Two things fall out of that:

1. **Accuracy is not deterministic.** One run in six produced a completely wrong answer (0/4
   assertions) with `finish=stop` — not truncation, not an error. The other five were 4/4.
2. **Generation length is wildly variable.** The same prompt cost between **3,396 and 10,598 tokens**
   (3.1×). Any "tokens per task" figure taken from one run is meaningless.

## Why

The lanes run at the sampling settings the directive fixed: `--temp 1.0 --top-p 0.95 --top-k 20`,
with no per-request seed. At temperature 1.0 the model samples a genuinely different trajectory on
each call, and some trajectories go wrong.

This is not a defect in the model or the runtime. It is what temperature 1.0 means, and it is a
deliberate configuration choice made for agentic work, where diversity helps. The mistake would be
to *measure* with it and then treat one sample as a capability estimate.

## What this invalidates

- **Any single-run, per-case comparison.** Earlier tables in this report showing "XXS 10/10 vs IQ3_S
  9/10" style differences are, at best, one draw each. `h1_ledger_parse` flipping 9/10 → 10/10 on
  re-run was exactly this.
- **The IQ3_S vs IQ3_XXS "tie" is not evidence of equality** — it is evidence that one draw each
  cannot separate them, which is a weaker and different statement.
- **"51/51 first-pass" for the engineering tasks** is a statement about *one run of three tasks per
  model*. It shows both models can do this work. It does not establish a success *rate*.

## What survives

The **structural** results are unaffected, because they do not depend on a lucky sample:

- the tokenizer fix (400 → 200 on the same payload) is deterministic;
- the allocation invariants are deterministic;
- the NVMe restart improvement (56.6 s → 15.6 s, three alternating rounds) is a timing measurement;
- the Mac feasibility blockers are deterministic (an artifact that cannot load; arithmetic that does
  not fit);
- **the engineering acceptance results are far more robust than single-shot QA**, because the task
  is "produce a file that passes 21 hidden tests" — a model that writes a correct implementation
  passes regardless of which tokens it emitted on the way there. But they are still single runs.

## What should be done about it

1. Grade capability with **repetitions, reported as a rate with a spread** — five is a floor, ten is
   better. `runners/repeat_suite.py` exists for this and reports per-case pass rate and median cost.
2. Where a *deterministic* grade is wanted, set `temperature 0` and a fixed seed **for the
   qualification run only** — and then say so, because that measures a different operating mode than
   the one the lanes are configured for.
3. Never quote tokens-per-task from a single run. Quote the median over repetitions.
4. Treat a case that passes once as unproven, and a case that fails once as unproven in the other
   direction. `c3` is 5/6, not 100 % and not 0 %.

## The honest status of the A/B question

After everything today, the defensible statement is:

> Both configurations complete the same bounded engineering tasks and pass the same hidden
> acceptance suites. No measurement taken today separates them on engineering accuracy, and the
> measurements that exist are too few and too noisy to rank them on reliability or cost.

That is a real answer, even though it is not the tidy one. Answering it properly needs repetitions
on a wider task set, which is the first item in the next-experiment list.
