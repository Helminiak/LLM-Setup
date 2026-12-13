# OFEB-100 — authoritative source baseline (Stage 1)

Every claim in an assignment must be tagged with one of these provenance classes. Untagged assertions are
not permitted in an assignment.

- `[EXCHANGE]` — published exchange rule or contract specification. Cite the document.
- `[VENDOR]` — vendor behaviour the owner has verified in our own systems. Cite the artifact (repo path,
  evidence file, receipt) that proves it.
- `[OWNER]` — requirement defined by the owner for our trading system. Not a market fact.
- `[EMPIRICAL]` — measured on our data, with the measurement recorded. State sample and method.
- `[HYPOTHESIS]` — unvalidated belief. May appear as a premise of a task, never as a graded truth.

## ES (E-mini S&P 500) — verified 2026-12-12 against CME Group's own contract specification page

Source: https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs

| Property | Value | Class |
|---|---|---|
| Contract unit | $50 × S&P 500 index | `[EXCHANGE]` |
| Minimum price fluctuation, outright | 0.25 index points = $12.50 | `[EXCHANGE]` |
| Minimum price fluctuation, calendar spread | 0.05 index points = $2.50 | `[EXCHANGE]` |
| Minimum price fluctuation, TACO / BTIC / TMAC | 0.05 index points = $2.50 | `[EXCHANGE]` |
| Product code | ES (Globex, ClearPort, clearing); EST/BTIC, ESQ/TACO, ESX/TMAC | `[EXCHANGE]` |
| Settlement | Financially settled | `[EXCHANGE]` |
| Globex hours | Sun 18:00 – Fri 17:00 ET, daily maintenance 17:00–18:00 ET | `[EXCHANGE]` |

Consequences that assignments may grade, all derivable from the table above and therefore `[EXCHANGE]`:

- one point = $50 per contract; one tick = $12.50 per contract; four ticks = one point.
- a calendar-spread fill at 0.05 is $2.50 per spread, **not** $12.50. Confusing outright and spread tick
  values is a real and gradeable engineering defect.
- price arithmetic in ticks must be exact: 0.25 cannot be represented in binary floating point, so an
  assignment that involves prices uses integer ticks or exact decimal strings, never float accumulation.
- money in integer cents: $12.50 = 1250 cents, so P&L never rounds through a float.

## Market data — MDP 3.0 and MBO

What assignments may assert as `[EXCHANGE]`: MDP 3.0 carries per-channel packet sequence numbers; a gap
in those sequence numbers means the receiver missed data and must recover before trusting the book; MBO
carries per-order add/modify/delete events with order identifiers, and MBP carries aggregated price levels.
Where an assignment needs a specific tag value or packet layout, it must either cite the CME MDP 3.0
document or be expressed as the owner's synthetic protocol explicitly labelled `[OWNER]` fixture format —
never as invented CME behaviour.

Anything about queue position, implied behaviour during a burst, or recovery timing that is not published
must be `[HYPOTHESIS]` and may only appear as an assumption the candidate is told to accept, not as
something graded as universally true.

## Rithmic

`[VENDOR]` only, with an artifact. Our bridge evidence lives in the `rithmic-nt8-bridge` repository
(order-event lifecycle, acknowledgement and rejection semantics, sequence handling). An assignment may
require the candidate to implement against a **stated, simplified** event contract, labelled `[OWNER]`
fixture semantics, and must not claim that simplified contract is Rithmic's actual wire protocol. Where
Rithmic's true behaviour is unknown to us, the task says so and the candidate must identify the missing
specification rather than guess.

## NinjaTrader and Flow42

`[VENDOR]` for behaviour we have verified, `[OWNER]` for our integration requirements. Strategy lifecycle
order (historical vs realtime state, `OnBarUpdate`/`OnOrderUpdate`/`OnExecutionUpdate` ordering,
`CalculateOnBarClose` semantics) may only be asserted where we have verified it; otherwise the assignment
supplies its own explicit lifecycle contract and says it is ours.

## Statistics

`[ESTABLISHED]` may be used for standard results: a rolling estimate that uses only prior observations is
causal; overlapping windows create serial dependence and inflate effective sample size; walk-forward
separation is required to claim out-of-sample validity; selection bias and multiple testing inflate
apparent performance; signal-classification accuracy does not imply profitability; transaction costs can
invert a positive gross expectancy. These are method requirements, not claims about any specific market.

`[HYPOTHESIS]` covers everything about whether absorption, exhaustion, sweeps or icebergs predict
continuation in ES. Assignments test whether a candidate can reconstruct these states from evidence and
quantify uncertainty. They do not grade a belief about their predictive value.

## Prohibited in assignments

- presenting an owner hypothesis as a market law;
- inventing a vendor field, tag, message type or timing rule;
- using real licensed market data, account identifiers, credentials or proprietary source code;
- requiring float arithmetic for prices, quantities or money;
- grading a decision that depends on an unstated threshold without supplying it.
