# Q12 · Conditional rotations after a level touch

[OWNER] Implement rotations(request) in Python 3. Return only one fenced ```python
block containing the module. Use integer arithmetic or exact integer ratios throughout.
Allowed imports are collections, fractions, math, random and itertools. No I/O,
environment access, subprocesses or network. Each call gets fresh data in the same
module. Both calls must produce the exact answer. Budget 8192 tokens, grader timeout
300 seconds, isolated worker CPU budget 6 seconds across the suite. Research only,
non-capital-critical.

## Provenance

[OWNER] EVIDENCE-REGISTER Q12 cites E03 (evidence/label_outcomes.py, thin,
outcome and level_touch hypotheses) and E04 (evidence/aggregate.py, analyse).
Reuse E03's entry, first passage, cost, matched baseline and excursion window,
and E04's freeze gate, two-stage resampling, LOSO and retention rules. E04's
header describes joint correction but its code computes BH inside analyse(stop).
Follow the executable per-stop families. Preserve its uncapped raw tail statistic
even when zeros count twice. Exact ties round to even without binary conversion.
E03's thin() compares its --thin argument directly with the supplied nanosecond
timestamps, so its default 120 is a 120 ns gap, not 120 s; q12 does not claim
E03's executable establishes 120 s thinning. The 120-second rule below is an
explicit [OWNER] gap of 120000000000 ns. E03's outcome() updates MFE/MAE at the
crossing step before returning on stop or target, which q12 reuses by including
the crossing's full excursion and never extending observation past exit.

[OWNER] E02 (evidence/flow_engine.py, _detect_touch) supplies the source-count
and fade-direction concepts. E01 (evidence/FLOW42-MATRIX.md, Confluence) is
context only. This exercise adds a synthetic receipt cutoff, integer encodings,
ordered excursion distributions and deterministic group order.

## Input and selection

[OWNER] request is a dict with integer split (0 development, 1 validation,
2 holdout), frozen (0 or 1) and events. For split 1 or 2 with frozen 0 return
{"status":"blocked","rows":[],"retained":[]} before accessing events, which
may be absent. Definitions below are fixed for all splits.

[OWNER] Otherwise events is an unordered list of synthetic signal dicts.
session is a positive integer. event_time_ns, recv_time_ns and decision_time_ns
are nonnegative nanoseconds with event time no later than either other time.
sources is a positive integer known with the signal. dir is the proposed fade
(+1 long, -1 short, 0 unknown). Ignore unknown directions and signals received
after the decision. Group by session and h (1 for one source, 2 for two or more).
Within each group sort by event time, stable on ties. Keep the first then only
signals at least 120000000000 ns after the last kept one, across both directions.
Thin before examining outcomes. Identical replays therefore count once.

[OWNER] path and base are retrospective labels and cannot affect selection.
path is a contiguous list of integer tick offsets from a fixed session origin.
Index 0 is the next whole second after the signal, then one price per second
until session end or the supplied observation cutoff. Omit paths shorter than
two prices after thinning. base is a pair of precomputed session and direction
matched mean grid net returns in half-ticks for stops 8 and 12 respectively.
Inputs exclude pilot data and are already within the tradable signal window.

## Measurement

[OWNER] Independently for each stop S in [8,12] ticks, scan path indices 1
through min(900,len(path)-1) inclusive. Move in half-ticks is
2 * dir * (path[i] - path[0]) - 1, including adverse entry slippage.
At each step update MFE=max(0,all moves so far), MAE=max(0,all negated moves
so far). Stop first at move <= -2*S, else target at move >= 16. Include the
crossing's full excursion. Gross is -2*S or 16 on crossing, otherwise the
last move. Excess in half-ticks is gross minus 2 round-trip cost minus the
corresponding base. Never extend the observation past exit.

[OWNER] Return exactly {"status":"ok","rows":[...],"retained":[...]} for
any observations. With none return {"status":"empty","rows":[],"retained":[]}.
These and blocked above exhaust the string values. Each nonempty (stop,h)
produces one dict in ascending stop then h order with exactly these fields.
Use lists and integer values only within rows. Round once per reported field
to nearest integer, ties to even.

- [OWNER] stop, h, n (events), sessions (distinct contributing sessions),
  mfe and mae (separate ascending lists of all half-tick excursions with repeats).
- [OWNER] mean is pooled mean excess in thousandths of a tick. loso is a
  singleton list containing the minimum pooled mean excess after dropping
  each session in turn, in hundredths of a tick, or [] for one session.
  consistency is percent of sessions with strictly positive total excess among
  sessions with at least three events, or -1 if none qualify.
- [OWNER] ci is the session-block 95% interval for pooled mean excess in
  hundredths of a tick. Start Python random.Random(5) anew per stop, continuing
  across h in row order. For each of 2000 replicates first draw as many sessions
  as present with replacement from ascending session IDs. Then for each drawn
  occurrence in draw order sample its original event count with replacement
  from that session in time order. Use rng.choice once per draw, including
  singletons. Pool sampled events, sort the 2000 exact replicate means and
  report [index 50,index 1949] zero-based.
- [OWNER] raw is 5 * max(1,2 * min(count of means <= 0,count of means >= 0))
  in ten-thousandths. bh in the same units is Benjamini–Hochberg within
  this stop across all m nonempty groups. Sort by raw ascending, ranks from 1.
  At rank i report min(10000, minimum of raw[j]*m/j over ranks j >= i).

[OWNER] Retain h only if both stops have n >= 30, sessions >= 6,
consistency >= 70, positive mean and present strictly positive LOSO minimum
using reported values. BH is descriptive. Return qualifying h integers ranked
by descending worse (smaller) ci lower endpoint, then ascending h. There
are at most two groups, within E04's five-group cap. No qualifiers gives [].

## Boundaries

[OWNER] Synthetic research labels only. Windows can overlap after thinning.
Session resampling represents clustering, and one-session intervals provide
no evidence about between-session variation. No out-of-sample claim, live
execution, detector reconstruction, or raw baseline estimation is scored.
No marker data from either side of the 55 discovery / 74 holdout split is used.
[EXCHANGE] No exchange rules asserted. [VENDOR] No commercial equivalence
asserted. [EMPIRICAL] No measured market result supplied. [HYPOTHESIS]
Whether coincident sources predict better rotations remains open.
