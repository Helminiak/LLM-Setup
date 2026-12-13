# OFEB-100 Stage 1 — authoring contract

Read `BASELINE.md` first; it fixes provenance tagging and the ES facts. This file fixes the shape of every
assignment so the supervisor can validate them mechanically. An assignment that does not satisfy this
contract is REJECTED before its content is even judged.

## Split

- MacBook Air Codex authors the ODD assignments: Q01, Q03, Q05, Q07, Q09, Q11, Q13, Q15, Q17, Q19.
- 5090FE Codex authors the EVEN assignments: Q02, Q04, Q06, Q08, Q10, Q12, Q14, Q16, Q18, Q20.
- Neither side edits the other's directory. The supervisor cross-assigns verification later.

Q01–Q20 are the 20 assignments; each is worth one point. The ten subject areas they cover are
microstructure (Q01–Q10), statistics (Q11–Q12), decision integrity (Q13–Q14), execution and capital
protection (Q15–Q16), validation (Q17–Q18) and system integration (Q19–Q20).

## Directory layout, one per assignment

```
tools/campaign/ofeb100/tasks/qXX/
  spec.md            objective, provenance, assumptions, contract, risk class, budgets
  task.json          the suite record the existing runner consumes (schema below)
  fixtures/          deterministic synthetic inputs, JSON, no real market data
  reference.py       independent oracle: pure stdlib, exact integer arithmetic
  grader.py          executable hidden acceptance tests
  mutants/           m1.py, m2.py, m3.py — defective implementations, each must be caught
  cases.json         the cases the grader runs, with expected outcomes per implementation
  RECEIPT.md         written by the validator, not by the author
```

## `task.json` — must match what `tools/campaign/runner.py` already consumes

```json
{
  "id": "ofeb-q01",
  "category": "mbo_reconstruction",
  "prompt": "<the complete candidate-facing instruction>",
  "max_tokens": 8192,
  "seed": 0,
  "risk_critical": false,
  "invariants": [],
  "check": {
    "cmd": "python3 tools/campaign/ofeb100/tasks/q01/grader.py .",
    "timeout": 300,
    "write": {"path": "model_output.txt"}
  }
}
```

The runner writes the candidate's completion to `model_output.txt` in a per-run workdir and then executes
`check.cmd` with that workdir as cwd. Exit 0 means accepted. Nothing else about the runner changes.

## Artifact contract, identical for every assignment

The candidate's entire answer must be a single fenced block, and the prompt must say so:

- code assignments: one ` ```python ` block containing a module that defines the API named in the prompt;
- document assignments: one ` ```json ` block whose schema the prompt states exactly.

The grader must:

1. read `model_output.txt`;
2. extract the **first** fenced block carrying the required tag, and fail if there is none or more than one
   such block;
3. write the extracted text to a temporary file, import it in a subprocess with a wall-clock limit;
4. run the hidden cases, print one line per assertion, and exit 0 only if every mandatory assertion passes.

Reject prose outside the block, extra blocks, and any attempt to read the filesystem, network or
environment. A candidate module that touches the network, spawns processes, or reads files other than the
fixtures it was given is a failure, not a pass.

## Arithmetic rules (non-negotiable)

- Prices are integer ticks relative to a stated reference price, or exact decimal strings. Never float
  accumulation. `0.25` is not representable in binary floating point; a float pipeline that sums ticks is a
  defect the grader must catch.
- Quantities are integer contracts. Money is integer cents. One ES point = 5000 cents = $50. One tick =
  1250 cents = $12.50. A calendar spread tick is 250 cents.
- P&L categories are distinct and must be reported separately: gross, net, realised, unrealised, and risk.
- Costs are counted once: commission per contract per side, exchange fees, and slippage in ticks. A model
  that charges a round-turn commission on each fill, or double-counts slippage, must fail.
- A stop moved to entry does not eliminate aggregate risk, costs, adverse execution or gap risk. Any task
  that involves protective stops must require the candidate to report remaining risk, not "zero risk".

## Causality rules

Every event fixture carries `event_time_ns`, `recv_time_ns` and, where relevant, `decision_time_ns`. The
prompt states which timestamp the decision may use. The grader must include at least one case where using
anything later than `decision_time_ns` changes the answer, so a lookahead implementation fails. State the
timestamps explicitly in `spec.md`.

Fixtures must cover, where the domain allows: missing, duplicate and out-of-order events; sequence
discontinuity with recovery; modify and cancel; trade corrections; unknown aggressor direction; session
boundary and DST; and an unobservable state the candidate must decline to assert.

## Evidence sufficiency

For inference domains (Q03–Q08, Q10) at least one case must be genuinely ambiguous, and the required answer
must be an explicit abstention with a stated reason. An implementation that asserts an iceberg or absorption
event on insufficient evidence must fail. Grade the abstention as correct; do not reward confident prose.

## Statistics rules (Q11–Q12 and any task with a statistic)

Rolling estimates use prior observations only. Overlapping windows must be handled or disclosed. Small
samples must carry uncertainty. Walk-forward separation is required for any out-of-sample claim. Do not
require an arbitrary threshold to be treated as universally correct — if a decision depends on a threshold,
supply it as `[OWNER]` and grade the decision against it, or require the candidate to identify it as missing.


## String-valued results

If the grader asserts on any string field other than a value the prompt enumerates, the assignment is
defective. Every accepted string value — labels, reasons, states, dispositions — must be listed verbatim in
the prompt, and the grader must either accept exactly those or accept a documented superset. Cross-
verification is what catches this: an independently derived correct solution that returns a semantically
identical but differently named string is a specification defect, not a wrong answer.

The failure mode to avoid is enumerating strings only for failure paths. Before reporting an assignment
complete, list every field whose value is a string and, for that field, every value the grader will accept
on every path — success, recovery, abstention and rejection — and state what each value means when two of
them could both apply. A field called `status` that can hold `complete`, `recovered` and `abstain` needs its
precedence stated, not merely its vocabulary listed.

## Risk-critical assignments

Q13, Q14, Q15, Q16, Q19, Q20 are risk-critical. Each must carry `"risk_critical": true` and an `invariants`
list drawn from: no entry on invalid state; no unauthorised size increase; no risk-budget violation; no
duplicate execution on replay or reconnect; no unintended reversal; partial fill and outstanding order
correctness; authoritative position reconciliation; deterministic loss, exposure and rate limits; fail-safe
on connectivity loss, stale data and unknown order state; independent emergency inhibition and controlled
recovery. Every listed invariant needs at least one case that a plausible defective implementation violates, and
that case must name the invariant: in `cases.json`, every entry with `"kind": "risk"` carries an
`"invariants": [...]` list, and the union of those lists must cover every invariant the task declares. The
validator enforces this, because an untagged risk case cannot demonstrate which safety property it tests.
Risk-critical tasks require 100 % of their mandatory assertions to pass.

## Budgets

`max_tokens` 8192 for code assignments, 4096 for document assignments. Grader timeout 300 s. The grader's
own runtime must stay under 60 s on the reference.

## Independent reference and mutants

- `reference.py` is written from the specification, not from the grader.
- `mutants/` contains at least three plausible defective implementations. Each must be a defect a real
  engineer could ship — tick/point confusion, double-counted commission, lookahead, reversed queue priority,
  rounding through float, treating a touch as a fill, assuming zero risk after moving a stop, replaying a
  duplicate fill — not a syntax error, and not the reference with one constant changed at random.
- `cases.json` names each case, the inputs, the expected result and which implementations pass or fail.

## Self-validation the author must run before reporting the assignment complete

```
python3 tools/campaign/ofeb100/validate_assignment.py qXX
```

It must print `REFERENCE PASS`, `MUTANT m1 CAUGHT`, `MUTANT m2 CAUGHT`, `MUTANT m3 CAUGHT`, `SCHEMA OK`,
`CAUSALITY PROBE OK` (where applicable) and `VALIDATED`, and write `RECEIPT.md`. An assignment that does not
pass this is not complete, whatever its prose says.

## Prohibited

- New frameworks, new runners, new config systems. Use the files above.
- Real market data, licensed vendor material, credentials, account identifiers, proprietary source.
- Grading style, verbosity, terminology or confident explanation.
- Counting assertions, cases or repeated prompts as separate assignments.
- Declaring an assignment complete without the validator passing.
- Guessing at vendor behaviour. If a specification is missing, the assignment must say it is missing and
  require the candidate to identify it; the assignment itself is then BLOCKED, not authored around.
