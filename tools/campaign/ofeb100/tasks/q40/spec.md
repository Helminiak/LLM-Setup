# q40 — a permissive grader can mark an impossible trace as passing

## Objective

The candidate audits a suite result record, not an implementation's internal tests. The stated artifact contract is
an exact integer prefix-position rule: every reported position must equal the initial position plus all fills through
that step. A permissive grader may have marked a defective result as passing because it checked only a final position,
or because it ignored the initial position. The candidate must identify the pass-marked implementation whose trace
cannot have come from the stated rule and provide the first step that witnesses the contradiction.

## Contract and precedence

`fills` is ordered. Steps are one-based, and the expected position at step `k` is the integer prefix sum beginning at
`initial_position_units` and including `fills[0]` through `fills[k-1]`. A valid implementation trace has exactly one
entry per fill, with the corresponding step in order. A pass-marked trace with fewer entries than fills, after
every reported entry matches its step and prefix position, yields a witness at the first missing one-based step:
`witness_step` is the number of reported entries plus 1, `expected_position_units` is the exact prefix position at
that step, and `reported_position_units` is `0`. A pass-marked trace with more entries than fills yields a witness
at the first extra one-based step: `witness_step` is the number of fills plus 1, `expected_position_units` is `0`,
and `reported_position_units` is that extra entry's `position_units`. An entry whose `step` field is not its
one-based position is a mismatch at that position. Each `reported_trace` position is an integer; no interval or
distribution is returned. An empty `fills` list has an empty expected trace and therefore supplies no witness when a
pass-marked trace is also empty, but a non-empty pass-marked trace against an empty expected trace yields a witness
at step 1 with `expected_position_units` `0` and `reported_position_units` equal to its first entry's
`position_units`.

Only `pass_mark=1` rows can be the impossible passing result sought here; `pass_mark=0` is already an acknowledged
failure and is not selected. Implementations are scanned in input order and positions in step order. The first
pass-marked mismatch wins, including a mismatch at step 1 or in the middle of a trace whose final position happens to
be correct. On a witness, the exact fields are `status=FAULT_FOUND`, `faulty_implementation_id` (integer),
`witness_step` (integer), `expected_position_units` (integer), `reported_position_units` (integer), and
`fault_reason=PASS_MARK_CONTRADICTS_STEP_RULE`. With no witness, the exact sentinel fields are status
`NO_FAULT_WITNESS`, implementation and step `-1`, both position fields `0`, and reason
`NO_PASS_RESULT_CONTRADICTS_RULE`. These paths and all strings are fully enumerated; a pass mark alone or a final
position alone never establishes a fault.

## Provenance

- E08 in `EVIDENCE-REGISTER.md` establishes that captured execution records can contain grouped, ordered integer event
  evidence and that integrity must be checked rather than assumed. q40 reuses the ordered-record audit principle only.
- E10 establishes the need for reconciliation across lifecycle records; q40 uses a synthetic prefix reconciliation
  contract and does not claim to reproduce Rithmic wire semantics.
- Exact prefix arithmetic, trace shape, pass-mark precedence, first-witness selection, and output sentinels are new
  `[OWNER]` interface rules. The suite defect is intentionally synthetic and is not evidence about any production grader.

## Boundaries

- `[EXCHANGE]` No exchange sequence, venue position, tick-size, or order lifecycle rule is inferred; `units` are
  synthetic integers.
- `[VENDOR]` E08/E10 are behavioural references for ordered evidence and reconciliation only; no vendor grader or
  protocol is treated as ground truth.
- `[EMPIRICAL]` No measurement, distribution, or replay result is introduced by q40.
- `[OWNER]` Prefix encoding, one-based steps, pass-mark filtering, precedence, and all output strings/sentinels are
  authored for this assignment.
- `[HYPOTHESIS]` A contradictory pass result indicates a suite/audit defect under this contract, not a claim about
  production strategy quality or profitability.

## Safety invariants

- `position_reconciliation`: every pass-marked trace is checked at every step from the exact initial position; a final
  value that happens to agree cannot conceal a middle-step mismatch.
- `deterministic_limits`: only a concrete pass-marked mismatch can produce FAULT_FOUND; no implementation or witness
  is named when all eligible traces agree.

The fixtures cover a middle-step defect with a restored final value, an initial-position boundary defect, a fully valid
suite, an empty event sequence, a short pass-marked trace that matches the prefix and then omits entries, a
pass-marked trace with an extra entry beyond the fills, a trace whose step field disagrees with its one-based
position, two faulty pass-marked implementations for input-order precedence, and an empty fills sequence with a
non-empty pass-marked trace. They therefore test both detection and the prohibition on unsupported fault claims.
