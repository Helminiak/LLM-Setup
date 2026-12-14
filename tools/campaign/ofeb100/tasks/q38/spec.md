# q38 — condition on the population the question asks about

## Objective

Two analyses of one record report different conclusions because they condition on different populations. The
candidate must route the answer by the question's required population, not by analysis order or by which conclusion
looks more useful. It must also report what the other population-specific analysis answers. If the required analysis
is absent, it must abstain rather than silently substitute the other population as a proxy.

## Provenance

- E04 in `EVIDENCE-REGISTER.md` requires independent-event and per-session population rules to be fixed before a
  screen is interpreted. This assignment reuses the population-definition discipline, not E04's numerical screen.
- E03 fixes causal outcome definitions before evaluation. The two population labels and conclusions here are
  synthetic inputs; no outcome is recomputed.
- E01/E05 describe commercial evidence with component-specific epistemic status. They are cited as behavioural and
  provenance references only; this assignment makes no claim that either commercial analysis uses these labels.
- Exact population routing, disagreement handling, and abstention are new `[OWNER]` interface rules.

## Contract and precedence

`question_population` is the required population. A matching analysis is selected by exact population equality,
regardless of list order or conclusion. On success, `answer` is the matching conclusion and
`other_population`/`other_conclusion` report the other analysis verbatim. If the required population is absent, the
abstention path wins: `answer`, `other_population`, and `other_conclusion` are all `NONE`, even if an analysis for
the other population exists. All returned strings and both-path field sets are enumerated in `task.json` and in the
fixtures. There is no interval, distribution, empty-set, or numeric output encoding.

## Boundaries

- `[EXCHANGE]` No exchange rule, tick-size rule, or order-type interpretation is used.
- `[VENDOR]` E01/E05 commercial evidence is not treated as ground truth and no vendor population semantics are
  claimed.
- `[EMPIRICAL]` E04's requirement to fix populations before evaluating a screen motivates the distinction; this
  assignment makes no new empirical estimate.
- `[OWNER]` The two population strings, three conclusion strings, exact matching rule, precedence, and output
  vocabulary are synthetic interface rules.
- `[HYPOTHESIS]` A positive or negative association is an input conclusion, not a finding validated by this task;
  no claim of causality or trading value is graded.

## Safety invariant

`failsafe_on_stale_or_unknown` means that an unavailable requested population produces an explicit abstention and
does not substitute the other population's analysis. One fixed analysis pair on record 3801 is queried for both
question populations (`all_eligible_required` and `signal_triggered_required`, whose requested conclusion is the more
favorable one in the latter), and `reverse_order_same_record` repeats the same record and conclusions with the
analysis list order reversed. The boundary/risk case removes the requested analysis entirely.
