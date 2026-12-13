# Q08 · How much can missing aggressor evidence change delta?

## Provenance

[EMPIRICAL] E08, as recorded in E01 (evidence/FLOW42-MATRIX.md, final section),
reports both order IDs on 73% of TRADE records in the exporter archive and
391,764 execution groups in a 5.9-hour session. The complement measures missing
pairs. It does not establish the fraction lacking aggressor side or even
aggressor ID. No frequency is calibrated here.

[OWNER] E02 (evidence/flow_engine.py, on_trade and _agg_complete, lines 184–239)
supplies the completed execution group, summed print quantities and buy-positive
sign convention. Its BUY/else branch motivates the fallback audit only.
This task adds versioned group snapshots, explicit uncertainty, and bounds on
the effect of signing unresolved volume. E01 is contextual evidence only.

## Boundaries

[OWNER] This is a non-capital-critical reconstruction exercise. No trading
action, cost model, fitted statistic or holdout is involved. The inputs are
synthetic complete snapshots of individual executions. Session IDs replace
calendar conversion. Revisions can skip numbers because each replaces the
whole group. Packet recovery and resting-order changes are outside the API.
Budget 8192 tokens, 300 seconds for the check, 12 seconds for the isolated worker.

[EXCHANGE] No exchange encoding or direction rule is assumed.
[VENDOR] No commercial detector or wire behaviour is scored.
[HYPOTHESIS] Any claim that missing signs favour one side, or that delta
predicts returns, remains untested.

## Candidate contract

[OWNER] Return exactly one fenced block starting with ```python and ending
with ```, with no other text or fences. Define a pure Python function
`classify(data)`. Use builtins only, no imports, I/O, environment, process
or network access. Use exact integers throughout. Return only the specified
dict with ordinary lists, strings and integers. Repeated calls in one module
must give the same result on fresh copies. Both calls are scored.

[OWNER] Input is a dict with integer session, decision_time_ns and a list
events in arbitrary order. Each event is a dict with integer session, group,
revision, event_time_ns, recv_time_ns and a list prints. Timestamps are
nonnegative nanoseconds on a common clock. IDs and revisions are positive.
Filter to matching session and BOTH timestamps <= decision_time_ns before
selecting the highest revision per group. Equal revisions for a group in
a session have identical content apart from receipt time. Count once.
An empty prints list cancels the group. Never revive an earlier revision
when the winner is empty. Inputs are valid and may have no events.

[OWNER] Each print is [contracts, aggressor_id, side]. Contracts are positive.
ID zero means absent, positive IDs are opaque and agree where present within
a group. Side 1 means buy, -1 sell, 0 unavailable. ID presence neither proves
nor gates side. Each surviving group represents one completed execution.
Sum ALL its contracts. Ignore zero sides when collecting evidence. If both
signs occur return side 0 and reason "conflict". If neither occurs return
side 0 and "missing". Otherwise apply the sole sign to the entire group
with "observed". Side 0 is an explicit abstention. Never borrow evidence
from another group.

[OWNER] Return exactly these keys. Output strings are case sensitive.

- groups — rows [group, contracts, side, reason] in ascending numeric group order.
- buy, sell, unknown — contract totals for sides 1, -1, 0 respectively.
- delta — D = buy minus sell.
- bounds — inclusive [D - unknown, D + unknown], the extreme possible full
  deltas allowing each unresolved group either sign. Interior values need
  not all be attainable.
- fallback_delta — assign every unresolved group to sell, preserving known signs.
- bias — fallback_delta minus D, a deterministic shift relative to known
  volume delta. Actual error against unseen true signs is unknowable.
- direction — "buy" if the lower bound is strictly positive, "sell" if the
  upper bound is strictly negative, "flat" if both are zero, otherwise
  "abstain". Thus a nontrivial interval touching zero requires abstention.

[OWNER] For no surviving groups use [], zero totals and deltas, bias 0,
bounds [0, 0] and "flat". For a known buy of 3 and missing group of 4,
D is 3, bounds are [-1, 7], fallback_delta is -1, bias is -4 and direction
is "abstain".
