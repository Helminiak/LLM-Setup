# Q01 Individual-order MBO reconstruction

[OWNER] Implement `reconstruct(case)` for the synthetic order stream below. Reconstruct the book
known at one decision instant and report displayed contracts ahead of selected order IDs.

## Candidate contract

[OWNER] Return exactly one fenced ```python block containing your module, with the closing fence on
its own line. The entire response must consist of that block and optional surrounding whitespace.
Define `reconstruct(case)`. The grader passes a decoded JSON object and expects plain JSON-shaped
Python values (dict with string keys, list, str, int, None). Do not read files or the environment,
access the network, spawn processes, or perform other external I/O. The module runs in an isolated
Python subprocess. Use pure Python or the following standard-library modules if needed: `bisect`,
`collections`, `dataclasses`, `enum`, `functools`, `heapq`, `itertools`, `operator`, `typing`. Use these for ordinary computation. The grader
checks both calls on fresh copies of each input in one process. Do not use reflection.

[OWNER] Use integer arithmetic throughout. Prices are integer ticks relative to a synthetic
reference price of 0, quantities are integer contracts, and money is outside this task. Integers can
exceed the range of exact binary64 integer representation. Float literals, float conversion and true
division are disallowed. Timestamps and sequences are also integers.

[OWNER] Input keys:
- `decision_time_ns` is the inclusive receive-time cutoff in UTC epoch nanoseconds.
- `sessions` contains objects with string `session` and UTC epoch nanosecond boundaries `open_ns`
  and `close_ns`. Intervals are nonoverlapping and half-open, including the open and excluding the
  close. Use the supplied UTC boundaries even when the UTC offset of the schedule shifts.
- `events` contains records in arbitrary list order. Each has `session`, `kind`, `event_time_ns` and
  `recv_time_ns`. Source timestamps can be nonmonotone in sequence order. Apply only records with
  `recv_time_ns <= decision_time_ns`. Select the session containing the cutoff and ignore records
  from every other session. Sequence numbers start at 1 within each session.
- `probes` is a list of distinct string order IDs. An ID can recur in another session.

[OWNER] Each `snapshot` record has `through_seq >= 0` and an `orders` list giving the complete book
after that sequence. Each order has `order_id` (string), `side` (`bid` or `ask`), `price_ticks`
and positive `qty`. For orders at the same side and price, earlier list entries have priority.
Choose the eligible snapshot with the largest `through_seq`. Equal-watermark snapshots have
identical books. A snapshot proves all sequences through its watermark, including any missing
increments. Snapshots are separate from increment records and consume no sequence.

[OWNER] Every other record has a `seq`. Only one payload exists for a given session and sequence.
Retransmissions repeat it, with possibly different receive times. Deduplicate eligible increments
by sequence, discard sequences at or below the chosen snapshot's watermark and apply the
contiguous suffix in ascending sequence order. If there is an eligible sequence beyond the first
missing sequence, the book is unusable. With no higher observed sequence, the available feed
cannot establish any unseen tail. Report the book through the last contiguous sequence.

[OWNER] Increment semantics:
- `add` supplies the four order fields and joins the back of the queue at that side and price.
- `modify` supplies `order_id`, `price_ticks` and positive `qty` (the new total displayed quantity).
  Side stays fixed. At the same price, an unchanged or reduced quantity keeps priority. A price
  change or size increase loses priority and joins the back at the resulting level.
- `execute` supplies `order_id` and positive `qty` to subtract from the displayed quantity.
  A partial execution retains priority. An execution that reduces quantity to zero removes the order.
- `cancel` supplies `order_id` and removes the full remaining order.
- `trade_correction` supplies only the common fields and sequence. It is informational and consumes
  the sequence without changing orders. Book changes require an explicit order increment.

[OWNER] Snapshots have unique live IDs. Along any contiguous replay from its correct snapshot,
adds use inactive IDs and modify, execute and cancel use live IDs. Executions do not exceed live
quantity. The inputs require no malformed-record or contradictory-retransmission handling.

[OWNER] Return exactly these keys:
- `status` is `CLOSED` if there is no active session, `UNSYNCED` if the active session has no
  eligible snapshot, `GAP` if a sequence hole is visible, and `LIVE` otherwise.
- `next_seq` is null (`None`) for `CLOSED` and `UNSYNCED`. It is the first missing sequence for
  `GAP` and the last applied sequence plus one for `LIVE` (watermark plus one for an empty suffix).
- `bids` and `asks` are null unless `LIVE`. In `LIVE` each is a list of levels with keys
  `price_ticks` and `orders`. Sort bid levels by descending price and ask levels by ascending
  price. Each level's `orders` is a front-to-back list of objects with keys `order_id` and `qty`.
  An empty side is an empty list.
- `ahead_qty` is null unless `LIVE`. In `LIVE` it maps every probe ID to the sum of displayed
  contracts ahead of it at the same side and price, or null if that order is absent.

[OWNER] This contract supplies synthetic sequencing, snapshots, session boundaries and priority
rules. Real feed layouts, retransmission and recovery protocols, exchange priority and hidden
liquidity are outside the available specification. The returned quantities describe only
observable synthetic displayed orders.

## Acceptance

[OWNER] This is a non-risk-critical code task with an 8192-token completion budget and a 300-second
grader budget. Each mandatory case compares the full result, including exact Python integer types.
The replay cases cover amendments, both sides' price sorting, full and partial executions,
corrections, duplicate and reordered records, visible gaps, replay and snapshot recovery, receipt
cutoffs and UTC session boundaries. Case expectations are fixed independently of the reference.

## Provenance

[OWNER] The Q01 row of EVIDENCE-REGISTER.md points to E02, evidence/flow_engine.py
lines 142–181. Reuse its order ID lookup, replacement of displayed size, removal of the
old level contribution and deletion of empty levels. This exercise adds explicit order
queues, execution decrements, point-in-time recovery and probe quantities. Its valid
input guarantees remove the need for fallback handling of unknown IDs.

[EMPIRICAL] E08, summarized in E01 (evidence/FLOW42-MATRIX.md, line 25), reports both
aggressor and passive IDs on 73% of TRADE records in a 5.9-hour exporter sample.
This supports using IDs when available. The capture summary is context only.
Every synthetic execute names its passive order explicitly.

## Boundaries

[OWNER] The three scored properties are receive_cutoff (inclusive receipt within
the chosen session), contiguous_replay (snapshot plus unbroken suffix before
publishing), and displayed_priority (order and quantity ahead under the supplied
rules). On a visible gap, suppress even a known prefix. On a late recovery,
retain the gap until recovery is visible. Each invocation starts from its input.

[EXCHANGE] BASELINE.md, Market data, distinguishes individual order updates
from aggregated depth. No exchange message layout or recovery timing is scored.
[VENDOR] No commercial detector or vendor feed is an oracle here.
[HYPOTHESIS] Actual queue priority and fill likelihood cannot be established
from these IDs. Only the stated synthetic priority convention is graded.
[OWNER] Aggressor classification, hidden orders, trading decisions, and capital
controls are outside this reconstruction task.
