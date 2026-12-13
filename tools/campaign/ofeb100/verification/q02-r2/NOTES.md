# Q02 independent verification

The repaired duplicate rule is determinate. Filter by the call’s inclusive `recv_time_ns` horizon, group eligible records by `seq`, and compare every field except `recv_time_ns`. The earliest arrival in an identical group supplies one replay event, and each further eligible copy increments `duplicate_count`. A difference in any other field produces `conflicting_duplicate`. This includes differences in the embedded `decision_time_ns`, which is material to identity and has no effect on eligibility.

`dst_duplicate.json` agrees. The two seq 11 records differ only in receive time, 200 and 250 ns, and both are eligible at 900 ns. The stream bootstraps at seq 10, applies seq 11 once, and ends at seq 12 with `complete`, `duplicate_count=1`, sessions `DST-20261101-A` and `DST-20261101-B`, bids `[[99, 2], [100, 1]]`, and asks `[[101, 1]]` under the ascending sort interpretation below. The session change does not reset replay or the book.

| Other supplied input | Independent derivation |
| --- | --- |
| `causality.json` | Seq 2 arrives after the horizon. Seq 1 gives `complete`, bids `[[100, 2]]`, and no asks. |
| `recovery.json` | Replay seq 1 and 2, replace the book with snapshot 3, and apply seq 4 once. The result is `recovered` at seq 4, one duplicate, bids `[[100, 2]]`, and asks `[[101, 4]]`. |
| `unrecovered_gap.json` | Seq 3 requires snapshot 2. Its absence gives `abstain` with reason `unrecovered_gap`. |

## Remaining interpretations, most consequential first

1. The task asks for sorted price levels without naming a direction for each side. The module sorts both sides in ascending numerical order. Sorting bids high to low and asks low to high is also a conventional book presentation. The DST fixture has two bid levels, so the choice changes the returned array even though the book is identical.
2. `modify` replaces price and quantity. The module validates the supplied side and preserves the stored side. A well-formed opposite side could instead be rejected as inconsistent. The task lists nonpositive quantity and malformed side or price as invalid; the module checks all three even for `cancel`, which uses only `order_id` to remove the order. The fixtures exercise neither side changes nor cancel field validation.
3. The abstention reasons are specified. The accompanying values and precedence among simultaneous failure types lack a separate rule. The module checks duplicate conflicts before replay and keeps empty book/session data and `last_seq=null` for an early conflict or no data. For a failed replay transition or gap, it returns the applied prefix and the most recent authoritative sequence, including any used snapshot. It counts retransmissions detected before the first conflict. Alternatives include clearing book data for all abstentions or evaluating failures in replay order.
4. The module counts sessions from applied events and used snapshots, accepts reuse of an order ID after removal, and validates snapshot order rows for duplicate IDs and the same side, price, and quantity constraints as live orders. Snapshot-only session IDs, ID reuse, and invalid snapshot rows are unexemplified. Equal-sequence snapshots are explicitly identical, and the first eligible event explicitly needs no snapshot; the fixtures do not exercise multiple identical snapshots.

Independent probes reversed each fixture’s input order, placed the retransmission exactly on and just beyond the horizon, varied each non-receive field in isolation, and checked that a conflict arriving after the horizon is excluded. There are no supplied outputs. Fixture agreement here means that the supplied records instantiate the described rule and permit the trace above.
