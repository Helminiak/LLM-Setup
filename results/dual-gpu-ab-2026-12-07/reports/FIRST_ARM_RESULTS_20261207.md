# First real arm results — 2026-12-07 20:02–20:03 ET

Two arms ran concurrently on the two 5090s against the frozen base artifacts. They are real
measurements, and they are **not yet a comparison**: one repeat, five tasks, and two of the five
tasks were truncated by their token budget in one arm and one in the other. Reported as measured,
with the defects they exposed fixed afterwards (this file is the evidence of what the harness did
before those fixes).

## Runs

| arm | GPU | accepted | first pass | accepted/h | median wall | truncations | completion tokens |
|---|---|---|---|---|---|---|---|
| exp-08-q8engram | 0 | 3/5 | 0.60 | 182.61 | 7,081 ms | 2 | 10,725 |
| exp-01-pi-v3-s1.0 | 1 | 2/5 | 0.40 | 109.17 | 12,257 ms | 1 | 7,545 |

Per task:

    task              q8engram                      pi-v3-s1.0
    eng05-fix         accepted, 640 tok, 4.7 s      accepted, 539 tok, 2.9 s
    eng05-fresh       REJECTED, 6144 tok, LENGTH    REJECTED, 4199 tok, stop
    num-half-even     REJECTED, 2048 tok, LENGTH    REJECTED, 2048 tok, LENGTH
    serialize         accepted, 1590 tok, 7.1 s     accepted, 580 tok, 12.3 s
    longctx           accepted, 173 tok, 4.1 s      REJECTED, 179 tok, 1.1 s

Both runs: 0 request errors. Distinct outputs 4/5 and 5/5 — the q8engram run produced one duplicate
pair, which with a single repeat is worth watching rather than explaining away.

## The one result that matters independent of score

**Pi-Agent v3 loaded and served.** The adapter is mixed-rank (60 tensors at rank 64, 190 at rank 32)
under a single file-level alpha of 64, and this fork accepted it and produced well-formed generation
on every task. That was the open risk in the conversion work: the file was proven compatible by
tensor-name and scale analysis, and runtime acceptance was unproven. It is now proven for this build.

## What the numbers do not support

- A ranking. One repeat cannot separate arm effect from run-to-run variance, and the noise floor has
  not been measured yet (that is what the temp-1.0 control arm is for).
- "Pi-Agent v3 is slower." The pi-v3 arm spent 22–27 s on the two long generations while q8engram
  spent 9–30 s on different truncation patterns; the wall-clock difference is dominated by output
  length and truncation, not by decode rate.
- "Q8 engram is better." It accepted one more task, and that task (long-context retrieval) is the
  one most sensitive to engram precision — so the difference is plausible and unconfirmed at n=5.

## Defects these runs exposed, all fixed afterwards

1. **Reasoning tokens read as zero.** This server reports reasoning in
   `message.reasoning_content`, and `usage` carries no reasoning breakdown, so the metric that the
   directive ranks on was silently zero for every request. Now captured: raw character count plus a
   labelled estimate (chars/4), with the server's own count preferred when present.
2. **The spec's repeat count was ignored.** `--repeats` defaulted to 1 in the runner while every
   spec declares 2, so a run did not match its own spec. The runner now defaults to the spec value.
3. **Budgets truncated real work.** eng05-fresh hit 6144 and num-half-even hit 2048 on both arms,
   which penalises the model for the budget rather than for its capability and corrupts a
   comparison. Raised to 8192 and 3072.
4. **Stopping a lane was not verified.** `stop_lane` fired `systemctl stop` and never checked;
   a listener that survives holds VRAM while the run reports success. Now verified by unit state and
   port, with a term/kill fallback scoped to the port this run was given.

## Dual residency, measured

While both arms ran:

    GPU0 24,080 MiB   GPU1 25,096 MiB   (32,607 MiB each)
    host available    46.4 GiB of 61 GiB
    swap used         25.2 GiB (pre-existing, not caused by the arms)
    PSI memory        0.14      PSI io 58.09

Two lanes coexist without VRAM pressure, and the real cost is I/O pressure: **PSI io 58%** is
paging, because the two engram tables total 62.7 GB against 61 GB of RAM. That is the dual-GPU
constraint this campaign has to design around — memory pressure shows up as I/O wait, not as
allocation failure, so any "dual residency is free" conclusion would be wrong.

## Resource conflict after the runs

The two runs completed at 20:02:34 and 20:03:04. At **20:03:36** both qualification units
(`qwen4-lane-gpu0-nvme.service`, `gsq-iq3s-262144.service`) became active again, with the aliases
`qwen4-iq4xs-q8engram-gpu0-qualification` and `gsq-iq3s-candidate` — supervisor A's lanes, not this
campaign's. No lock file was re-created.

Consequences:
- the two results above are clean: they finished 32–92 seconds before the takeover;
- the release record is now correctly **invalid**: the guard re-checks liveness at every call and
  refuses with "lane :18997 is still listening", "unit is 'active'", "still has MainPID 3409266";
- no further lane work is admissible until those lanes are released again. That is the guard doing
  its job, not an obstacle to route around.

Residual weakness worth stating: the release record's liveness claims are re-checked, but its
`accepted_at` freshness window is 24 h, so a record could authorise a *later* release windows after
the same acceptance. The acceptance itself (interval complete, artifacts intact) remains true, so
this is a design choice rather than a hole — but it is the loosest part of the gate.
