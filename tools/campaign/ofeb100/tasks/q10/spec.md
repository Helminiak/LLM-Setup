# Q10 — Recognize the first auction excursion

## Provenance

[VENDOR] E05, evidence/THEORY_OF_OPERATION.md lines 7–12 and 21–22, records prior value and separate auction and tape outputs from inspection. E06 (EVIDENCE-REGISTER.md, Auction Engine dossier summary) describes 17 states and separate Structure and Tape Agreement scores. These are behavioural references only. The dossier itself is absent from this packet.

[OWNER] E01, evidence/FLOW42-MATRIX.md, Auction Engine row, marks local coverage partial and the 17-state classifier unbuilt. The register flags Q10 as contradictory. Developing levels in E02 profile_levels cannot supply the missing prior session. We supply fixed synthetic prior levels and keep structure separate from tape. We reuse E02 evidence/flow_engine.py defaults and _detect_breakouts (lines 37 and 450–479) for the two-tick break, anchored level, one-tick return and failure before 60-second acceptance. The executable test accepts a touch at maturity despite the docstring saying beyond. We explicitly adopt the executable ordering. Single-excursion selection, snapshot revisions, balance and abstention rules below are additions.

## Boundaries

[OWNER] Synthetic inference only, non-risk-critical. No order or control events, trading decisions, profile estimation, continuous path inference, cooldown, multi-break tracking or holdout markers. Session IDs avoid clock conversion even through DST. Corrections replace whole samples. No order modifications or cancels enter this feed. Budget 8192 tokens, check timeout 300 seconds, reference grading under 60 seconds.

[VENDOR] No Flow42 classifier replication, proprietary thresholds or wire behaviour are scored.
[EXCHANGE] No exchange rules or message encodings are assumed.
[EMPIRICAL] No measured performance or equivalence is claimed.
[HYPOTHESIS] Predictive value remains untested and ungraded.

## Candidate contract

[OWNER] Return exactly one fenced ```python block and nothing else. Define classify(data) as a deterministic Python 3 function using integer arithmetic only. No imports, I/O, process, environment or network access. Each case runs twice with fresh inputs in one module. Both results count.

[OWNER] data is a dict with integer session, decision_time_ns, prior (null or a dict with integer low < high known before session start), and events (list). Each sample is a dict of integers: session, seq (starts at 1 per session), revision (nonnegative), event_time_ns, recv_time_ns, price (ticks relative to a fixed session origin), delta (signed net aggressive contracts, positive for net buying). Only delta can also be null, meaning unknown. Times are nonnegative nanoseconds on one absolute clock. Inputs meet this schema.

[OWNER] Return exactly a dict with string keys state, reason, tape and integer key direction. Apply these rules in order. For every abstention return state "abstain", direction 0, tape "unknown" and the indicated reason.

1. [OWNER] Null prior gives "no_prior". Keep only matching session samples with BOTH times <= decision_time_ns. Empty gives "no_data". For each seq retain highest visible revision, ignoring list order. Tied winners identical in event_time_ns, price and delta count once regardless of receipt. Any disagreement among winners gives "conflict". If sequences are not contiguous from 1 to the highest visible seq, return "gap". Late replay can fill gaps. Event times strictly increase in seq order after reconciliation. No unseen tail is assumed.
2. [OWNER] In seq order find the first price >= high + 2 (direction 1, edge high) or <= low - 2 (direction -1, edge low). Without a break, at least two samples ALL inside [low, high] give state "balance", direction 0, tape "neutral". Otherwise abstain with "insufficient" (including a one-tick excursion without a break).
3. [OWNER] From that first break, inspect each later sample in order. First test direction * (price - edge) <= -1. If true, settle as "failed_auction". Otherwise if event_time_ns minus break event_time_ns >= 60000000000, settle as "imbalance". This order also applies at or after the deadline and on a jump across the opposite edge. Stop at first settlement. With none, abstain with "pending" even if the decision clock has advanced. Only observations settle an excursion.
4. [OWNER] Both settled states report the original break direction. Sum delta from break through settlement inclusive. Any null in that span yields tape "unknown". Otherwise direction times sum positive gives "agree", negative "oppose", zero "neutral". Tape never changes structure. Every non-abstaining result has reason "ok".

[OWNER] Example with prior [0,10], visible prices 12 then 9 exactly 60 seconds apart and deltas 3 then -5 gives {"state":"failed_auction","reason":"ok","direction":1,"tape":"oppose"}.
