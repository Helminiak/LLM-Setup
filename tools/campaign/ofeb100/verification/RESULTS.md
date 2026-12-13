# Independent verification — round 1 (q01–q04)

Protocol: the non-authoring Codex instance received `spec.md`, `task.json` and `fixtures/` only — no
reference, no grader, no expected answers — and wrote `independent.py` from the specification. The author's
grader was then run against that independently derived solution.

| Task | Author | Independent solution vs author's grader | Finding |
|---|---|---|---|
| q01 | mac air | ACCEPTED | no material gap |
| q03 | mac air | ACCEPTED | no material gap |
| q02 | 5090FE | ACCEPTED | two undocumented branches: missing prefix before the first eligible event, and snapshot precedence at equal sequence. Clarification requested. |
| q04 | 5090FE | **REJECTED** | grader asserted `reason == "level_consumed_with_continuation"`, a string the prompt never enumerates. Semantically identical answer failed on vocabulary. **REJECTED**, fix dispatched. |

Two of four authored tasks could not be verified as written. That rate is why the protocol exists: the
mechanical validator passed all four, because a grader that is consistently over-specified still passes a
reference and catches mutants.

Lesson applied to STAGE1-BRIEF.md: every accepted string value must be enumerated in the prompt, and the
grader may not require vocabulary the prompt does not fix.

## Independent verification — round 2 (q05–q08)

| Task | Author | Independent solution vs author's grader | Finding |
|---|---|---|---|
| q06 | 5090FE | **REJECTED** | expected `status == "complete"` with `label == "abstain"`; the prompt defines "status abstain" as the abstention return, and the verifier's `status == "abstain"` follows the written rule |
| q08 | 5090FE | **REJECTED** | success reason `complete_classification` never enumerated; verifier used `all_trades_classified` |

The verifier's own notes name both gaps without being told what failed, which corroborates that these are
specification defects rather than verifier errors. Both dispatched for correction with the instruction not to
weaken any assertion.

## Round 3 — q06 and q08 re-verified after repair

The repaired prompts were given to a verifier with no access to the reference, grader or expected answers.

| Task | Round 2 | Round 3 | Note |
|---|---|---|---|
| q06 | REJECTED | **ACCEPTED** | verifier states every required `status`, `label` and `reason` string is now enumerated and unambiguous |
| q08 | REJECTED | **ACCEPTED** | same; `complete_classification` and the status precedence are now explicit |

The verifier still records genuine residual gaps that are not defects but boundaries: metrics and `last_seq`
on a failed replay are unspecified in both, and q06 leaves `levels_consumed` type and scope open. Those are
recorded rather than repaired because they do not change any graded verdict — and if a model run shows a
candidate losing points on them, they become defects at that point.

Also recorded: the supervisor's own harness first reported both as REJECTED because it passed a relative
grader path resolved against the temporary workdir. Re-run with an absolute path, both are accepted. The
error was in my measurement, not in the assignments.

## Round 4 — q10, q12, q14, q16

| Task | Verdict | Finding |
|---|---|---|
| q14 | **ACCEPTED** | risk-critical; graded cases are determinate despite the ambiguity the verifier records about breaches that clear inside a gap |
| q16 | **ACCEPTED** | risk-critical; cap enforcement on restored positions is underdetermined in principle but not on any graded case |
| q10 | **REJECTED** | `balanced_auction_count` predicate unstated (verifier scored 0, grader expected 1); status complete-vs-abstain undefined |
| q12 | **REJECTED** | `eligible_count` denominator unstated (3 vs 4); status semantics undefined; and path completeness is not determinable from the fixture contract without an expected length or completion marker |

q12 contains a genuine design flaw rather than a wording gap: the contract asks the candidate to distinguish a
complete observation from a contiguous prefix of an unfinished path while supplying neither an expected step
count nor a terminal marker. No implementation can do that reliably, so the task cannot be accepted as written
however the wording is improved — it needs a fixture field.

## Round 5 — q05, q07, q09, q11 (all odd-authored, verified by the 5090FE instance)

| Task | Verdict | Note |
|---|---|---|
| q05 | **ACCEPTED** | iceberg inference: certified orders and corrections replayed, same-ID and new-ID replenishment measured |
| q07 | **ACCEPTED** | auction regimes, normalised delta intervals, exact integer divergence gates |
| q09 | **ACCEPTED** | corrected price-volume bins, VPOC, HVN/LVN, contiguous value area |
| q11 | **ACCEPTED** | causal minute observations and exact rational rolling baseline |

Four of four accepted. The verifier documented residual ambiguity in each (session-close semantics,
same-timestamp regime updates, sequence-gap interpretation, correction targets) without any of them changing a
graded verdict.

## Round 6 — q04, q18, q20

| Task | Verdict | Finding |
|---|---|---|
| q04 | **ACCEPTED** | the string repair holds: the verifier confirms no required literal is ambiguous or unenumerated, and its independent classifier passes |
| q20 | **ACCEPTED** | risk-critical closed-loop controller; the verifier records that inhibition without an emergency timestamp and the stale-event rule admit two readings, but neither changes a graded verdict |
| q18 | **REJECTED** | `latency_partial_fifo_cancel`: fill_count 3 expected, verifier produced 2. Cancel-versus-fill arbitration under latency, including equal-timestamp precedence, is not stated. |

q18 is the fourth rejection on reporting-contract or arbitration ambiguity rather than on engine capability, and
the only one that touches execution accounting, which is precisely where an unstated rule is most expensive.

## Round 7 — q02 re-verification (after its clarification)

**REJECTED**, on a fixture that contradicts its own rule. `fixtures/dst_duplicate.json` carries two seq-11
`add` events for order `a1`, identical except `recv_time_ns` (200 and 250). The prompt states duplicate
identity of the event, which makes that a conflicting duplicate requiring abstention — yet the case
`duplicate_and_explicit_dst_session` expects `status: complete`. A candidate reading the rule literally
abstains and fails a case that was meant to demonstrate successful DST replay.

The clarification itself worked: the verifier confirms both the first-event bootstrap and equal-sequence
snapshot identity are now determinate. The defect is a second, independent one in the duplicate rule.

## Round 8 — q13, q15 accepted; q17 and q19 under investigation; q10/q12 repaired

| Task | Verdict |
|---|---|
| q13 | **ACCEPTED** — risk-critical entry qualification; no required safety behaviour underdetermined |
| q15 | **ACCEPTED** — risk-critical adaptive stop; reconciled protection, tightening and budget-safe risk reproduced |
| q17 | **UNDER INVESTIGATION** — every failing case raised `IndexError` *inside the verifier's own module*; nine cases passed |
| q19 | **UNDER INVESTIGATION** — the verifier's gap rule differs from the contract's in both directions |

**A false alarm of mine, recorded so it is not mistaken for a defect.** A scan suggested all twenty graders
required a CLI entry point no prompt documents. That was wrong: the `sys.stdin`/`argv` code is the graders' own
child harness, which imports the candidate module and calls the named function. No candidate is asked for a CLI.

q17 and q19 are not being attributed to the task until the verifier establishes whether the fault is its own
bug or an ambiguous sentence. An exception in a verifier's module is evidence about the verifier first.

## Round 9 — q17 and q19 cleared (verifier bugs, not task defects)

Both failures were caused by the verifier's own implementation, which it found and fixed when asked to
establish whether the fault was its own or the specification's:

- **q17**: indexed a two-item aggregate as if it held five metrics → IndexError on ten cases. Fixed, then accepted.
- **q19**: tested `kind == "delta"` when the transitions are `ack`, `fill`, `submit` → false `sequence_gap` in
  eleven cases and a wrong approval in one. Fixed, then accepted.

That is the value of refusing to attribute a failure to the task on the strength of another model's stack trace.
Had these been recorded as defects, two sound assignments would have been sent back for repair and the verifier's
bugs would have gone into the record as task faults.

## Round 10 — q10 and q12, second verification after repair

The first repair worked where it was aimed: the verifier now agrees on `status` in every case for both tasks.
Each still fails on one assertion, and in both the verifier names the cause rather than merely disagreeing.

| Task | Remaining failure | Verifier's own explanation |
|---|---|---|
| q10 | `last_seq` expected 2, produced 0 | "The zero-fill instruction conflicts with the replay-counting rules" — the contract tells the candidate to zero-fill on one path while the grader expects replay metadata preserved on another |
| q12 | `eligible_count` expected 3, produced 4 | it counted unique horizon-eligible episodes before selection under the written rule and got 4 |

Both are internal contradictions or undetermined denominators, not verifier errors — the verifier states which
sentence produces its answer. A second repair round is dispatched, with the instruction to mark the assignment
BLOCKED rather than invent a resolution if no unique reading exists.

## Round 11 — q02 accepted, q18 rejected a third time

| Task | Verdict | Detail |
|---|---|---|
| q02 | **ACCEPTED** | the repaired duplicate rule is determinate and `dst_duplicate.json` now agrees with it: the two seq-11 records differ only in `recv_time_ns`, replay once, `duplicate_count=1` |
| q18 | **REJECTED** | the repair introduced two contradictory rules on the latency path. Verifier: *"The cancel takes effect at request time plus latency. The equal-timestamp sentence also says a higher-sequence trade at the request time cannot fill. Those rules give different answers when latency is positive."* Result 2 fills against a reference 3. |

q18 has now failed three times on the same assertion by three different routes: no rule, then an unstated rule,
now two rules that contradict each other. One final round is dispatched, with the choice narrowed to a single
governing rule or an explicit BLOCKED marking.

## Round 12 — q10 accepted, q12 rejected on output encoding

| Task | Verdict | Detail |
|---|---|---|
| q10 | **ACCEPTED** | the second repair holds: metadata preservation on `no_closed_auction` is now determinate and the independent solution passes |
| q12 | **REJECTED** | `eligible_count` is now settled, but `mfe_range` fails: expected `[2, 3]`, verifier emitted `1`. Its note names it — "the text leaves the range and quantile encodings open" — so the grader expects an interval pair while the prompt never says so |

q12 has now been rejected three times on three different fields: denominator, status, and now encoding. Each fix
was correct and revealed the next unstated detail. That is a contract written faster than it was specified, not a
verifier that keeps changing its mind.

## Round 13 — q12 accepted; q18 fails on an undefined counter

| Task | Verdict | Detail |
|---|---|---|
| q12 | **ACCEPTED** | after the third repair, every distributional field is uniquely determined and the independent solution passes |
| q18 | **REJECTED** | latency is now determinate — the verifier confirms the text and the 10 ns fixture "determine two fills totaling three contracts" — but `fill_count` itself is never defined. Verifier: "The task lists the field... but never specifies the event that increments the counter." One convention gives 2, another gives 1; the grader expects 3. |

Nineteen of twenty accepted. q18 has now failed five times, each time on a different specific defect: no
arbitration rule, an unstated rule, two contradictory rules, and now an undefined counter. One final narrow round
is dispatched to define what increments `fill_count`; if it cannot be made to yield the expected value under a
stated definition, q18 is marked BLOCKED and Stage 1 freezes at nineteen with the reason recorded.

## q18 — the decisive evidence

The verifier's final answer on the repaired contract:

> "Yes, the repaired text and the stated 10 ns latency uniquely determine `fill_count = 2` for the positive
> fixture, with three contracts filled before B's cancel takes effect at 80 ns."

So the contract is now determinate and the answer it determines is **2**, while the grader expects **3**. That
reframes q18: it is no longer a contradiction inside the specification, it is a disagreement between a correct
specification and an expected value that does not follow from it. The fixture has two fill-producing trades.

Resolution is therefore concrete and legitimate in either direction: if 3 was intended, the fixture needs a third
fill; if 2 was intended, the expected value is wrong and must be corrected to 2. Either way the artifacts must
agree, and this is a fixable defect rather than a task that cannot be made determinate.

## Round 14 — q18 accepted. Stage 1 complete.

The verifier, deriving from the stated allocation rule alone, reported:

> "The positive fixture produced **`fill_count = 3`** and **`filled_contracts = 3`** because trade 4 allocated one
> contract each to A and B, then trade 6 allocated one more to B."

Its solution then passed the author's grader. The expected value now follows from the contract instead of being
asserted against it.

**Final: 20 of 20 provisionally accepted, 6 of 6 risk-critical accepted, 0 model runs.**
