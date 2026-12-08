# Matched comparison: BASE-GSQ-001 vs Pi-Agent v3 @ scale 1.0 — 2026-12-07 20:36–20:42

Same model, same engram (BF16), same engine, same argv, same suite, same budgets, 2 repeats each.
**One variable differs: the adapter.** This is the first run set where a difference can be attributed
to a treatment rather than to run conditions.

## Headline

| metric | baseline | Pi-Agent v3 s1.0 | delta |
|---|---|---|---|
| accepted | 7/12 | 7/12 | equal |
| first pass (all attempts) | 0.583 | 0.583 | equal |
| first pass of decided attempts | 0.700 (7/10) | 0.583 (7/12) | −0.117 |
| truncations | 2 | 0 | −2 |
| accepted per hour | 80.37 | 100.03 | +24% |
| reasoning tokens | 53,126 | 30,963 | −42% |
| completion tokens | 72,978 | 43,447 | −40% |
| reasoning per accepted task | 7,589 | 4,423 | −42% |
| median wall time | 12,645 ms | 10,729 ms | −15% |

## Per task

    task                baseline                        pi-v3 s1.0
    eng05-fix      r0   accepted  937 tok               accepted   539 tok
    eng05-fix      r1   accepted  820 tok               accepted  1871 tok
    eng05-fresh    r0   rejected 16105 tok (stop)       rejected  4199 tok (stop)
    eng05-fresh    r1   rejected 16384 tok (LENGTH)     rejected  8871 tok (stop)
    eng06-analyser r0   ACCEPTED 11793 tok              rejected 15974 tok (stop)
    eng06-analyser r1   rejected 16384 tok (LENGTH)     rejected  5899 tok (stop)
    num-half-even  r0   rejected  3021 tok              ACCEPTED  2552 tok
    num-half-even  r1   accepted  3902 tok              accepted  1982 tok
    serialize      r0   accepted  1120 tok              accepted   580 tok
    serialize      r1   accepted  2006 tok              accepted   721 tok
    longctx        r0   rejected   263 tok              rejected   179 tok
    longctx        r1   accepted   243 tok              accepted    80 tok

## What this does and does not support

**Supported:** at equal accepted count, the adapter cut reasoning tokens by 42% and eliminated both
truncations, which raised accepted tasks per hour by 24%. That is the efficiency profile the
directive asks for — and it is not bought by answering less, because the accepted count is the same.

**Not supported:** an accuracy improvement. The seven accepted tasks are not the same seven. The
adapter *lost* the hardest task (ENG06, solved once by baseline at 11,793 tokens with 7,144 of them
reasoning) and *gained* one num-half-even pass. Swapping one success for another at n=2 is a trade,
not a gain, and the directive is explicit that a faster incorrect model is not an improvement.

**Also not supported:** "v3 reasons less, therefore it is better at reasoning." The two arms differ
in where they spend budget on the hardest task: baseline spent 11.8–16.4K tokens and got one pass;
v3 spent 5.9–16.0K and got none. A shorter attempt that fails is cheaper, not better.

## What would settle it

- more repeats: n=2 over 6 tasks is 12 samples; the ENG06 flip is a single event
- a larger task set, so one task cannot swing the total by 14%
- a scale arm (0.35 / 0.5) to see whether the efficiency gain is monotonic in adapter strength —
  a non-monotonic curve usually means the adapter is perturbing rather than improving
- the noise floor from repeated baseline runs, which is why there is now an `exp-00-baseline` control

## Measurement notes

Reasoning tokens were previously zero for every request because this server reports them in
`message.reasoning_content`, not in `usage`. They are now counted from that field (estimate =
chars/4) and dominate output: 73% of completion tokens on baseline, 71% on v3.

Budgets: 16384 for ENG05/ENG06, 4096 for the small tasks. The earlier 8192 runs truncated 7 of 12
requests in one arm, which measured the budget rather than the model.
