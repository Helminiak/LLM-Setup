# q06 correction — card t_b952fe57

Corrected the existing assignment, retaining ID, category, eight-argument API
and legacy status/label vocabulary. The source was the existing q06 at
`/home/joe/LLM-Setup/tools/campaign/ofeb100/tasks/q06`; the packet initially
contained no q06 files. The card body identifies that assignment as
PROVISIONALLY_ACCEPTED and records an earlier string-vocabulary correction.

Changes from that source:

- Sweep qualification now requires three distinct session-scoped aggressor
  IDs, 120 contracts (or the higher supplied threshold), three ticks of
  directed displacement, the complete consumed-level prefix, and a total
  three-second window including partial prints. Trades now explicitly carry
  an integer or null aggressor ID. Missing IDs/unknown direction yield the
  newly enumerated `insufficient_aggressor_evidence` reason.
- Documented the discrepancy between E01/register total-window wording and
  E02's adjacent-order gap implementation, and every deliberate owner
  extension. No vendor equivalence or true stop-order identity is claimed.
- Snapshot recovery now requires visible receive/decision timestamps, fully
  replaces depth, and resets inference evidence after a gap. Historical
  sessions/duplicate counts remain available. All error shapes, input domains
  and precedence are explicit.
- Replaced partial-key checks with complete literal expected results, an
  independent alternative implementation, invariant-tagged standalone
  mutants, and positive, negative, boundary, interaction, ambiguity and
  causality fixtures.
- Migrated the check envelope to `ofeb-grade/1`. The parent owns the complete
  plan and oracle; one child calls each case twice and returns snapshots of
  both results. The parent compares both, including second calls. Exits,
  missing results and exceptions cannot satisfy the grader.

The supplied packet validator imports `protocol.py` and hashes three support
modules that are absent from this packet. Validation uses a temporary root
with the packet validator unchanged and unchanged support modules copied
from the existing repository. No shared file or production assignment was
modified. See the packet-level validation log and checkpoint for commands,
results and support digests. The task itself is self-contained and its check
runs from an unrelated empty working directory.

Unspecified/outside scope: true stop orders, vendor detector internals,
predictive edge, queue priority and malformed inputs outside the stated
domain. These do not block the synthetic owner-defined classifier.
Independent A7 challenge remains a separate acceptance step; author-written
mutants and mechanical validation do not establish independent acceptance or
qualified hostile-code OS isolation.

## Audit repair (2026-12-14)

Closed the unexercised rules named by the newest independent audit verdict
without touching the reference, alternatives, mutants, prompt/spec or any
existing expected value. Eleven additive cases (58 -> 69): snapshot replaces
rather than merges the book; gap recovery resets cancel_qty, retains
duplicate_count and historical sessions; a gap requires an exact
snapshot_seq == next_seq - 1; cancellation requires target_trade_qty == 0;
opposite-side cancels and opposite-side unknown trades are excluded from
target evidence; a null aggressor ID on a target-side trade with a known
opposite-direction aggressor is uncertain; and displacement is the signed
first-to-last target-trade move, not max-min, absolute value or measured
from start_price_tick.
