# Q24 — Apply the completed prior-session value area

[OWNER] Implement `locate(payload)` in Python 3. Return the entire answer in a single ```python fenced block with no surrounding text. The grader calls the API twice in one process with identical input values and grades both results. Use Python's standard library. Filesystem, network, environment and subprocess access are prohibited.

## Input

[OWNER] The input is a dict with exactly the following keys. Prices are integer ES outright ticks relative to 5000.00 index points. All timestamps are integers in UTC nanoseconds on a synthetic clock. All rows concern the same ES outright instrument.

| Key | Value |
|---|---|
| `decision_time_ns` | Decision cutoff. |
| `current_session`, `prior_session` | Distinct integer session IDs. The upstream calendar explicitly supplies the immediately prior session ID, which need not be the current ID minus one. |
| `trade` | An object with `session`, `event_time_ns`, `recv_time_ns` and `price_ticks`, or `None`. |
| `profiles` | Unordered list of objects with `kind` (`completed` or `developing`), `session`, `revision` (positive integer), `event_time_ns`, `recv_time_ns` and `value_area_ticks` (closed interval `[VAL, VAH]` with `VAL <= VAH`). `completed` denotes a verified completed replay from the authoritative source. `developing` denotes a provisional chart snapshot. Repeated triples `(kind, session, revision)` are identical copies. An empty list yields no profile selections. |

[OWNER] Inputs conform to the schema. A source clock can report an event time later than receipt time. A row is available exactly when both time fields are at or before the cutoff. No maximum age applies to the supplied rows. The prior session is a historical reference by definition. A usable trade must be available and belong to `current_session`.

## Source selection and output

[OWNER] For the authoritative reference, select the largest numeric revision among available `completed` rows for `prior_session`. The revision orders corrections even when their timestamps disagree. Other rows cannot supply this reference. Separately, for the display comparison, take the available `developing` row for `current_session` with the greatest lexicographic tuple `(event_time_ns, recv_time_ns, revision)`. Either selection can be absent.

[OWNER] For each selected interval and a usable trade, return `below` if price is less than VAL, `above` if price exceeds VAH, and `inside` otherwise. Both endpoints count as inside, including a one-price interval. For the authoritative interval, distance is price minus VAL when below, price minus VAH when above, and zero inside.

[OWNER] Return a dict with exactly the following fields.

| Field | Value |
|---|---|
| `status` | First matching condition in order. `missing_trade` without a usable trade, `missing_completed_profile` without an authoritative reference, or `classified` otherwise. |
| `authoritative_revision` | Selected authoritative revision or `None` if absent, regardless of trade availability. |
| `value_area_ticks` | Selected authoritative interval as a two-element list `[VAL, VAH]`, or `None` if absent, regardless of trade availability. |
| `location` | Authoritative `below`, `inside` or `above` if both inputs exist, otherwise `None`. |
| `distance_ticks` | The authoritative signed integer distance defined above, or `None` if either input is absent. |
| `display_location` | Provisional `below`, `inside` or `above` if a display selection and a usable trade exist, otherwise `None`. |
| `comparison` | `unavailable` if either location is `None`, `agree` if the two locations match, or `disagree` if they differ. A display classification never changes the authoritative fields. |

## Provenance

- [OWNER] E02, [flow_engine.py](../../evidence/flow_engine.py), separates `profile_levels` for the developing session from the prior-session levels loaded by `--prior`, and records completed RTH levels in `on_second`. This assignment reuses that separation. The packet contains the engine source. The task supplies value bounds directly and does not score profile construction.
- [VENDOR] E05, [THEORY_OF_OPERATION.md](../../evidence/THEORY_OF_OPERATION.md), pipeline steps 2 and 5, is a decompilation-derived analysis documenting developing and completed profiles with prior-session value as an auction reference. E01, [FLOW42-MATRIX.md](../../evidence/FLOW42-MATRIX.md), records partial coverage and missing prior-session context for the local classifier. The packet has no paired chart and replay trace to adjudicate a discrepancy in live profile levels.
- [OWNER] There is no Q24 register row in EVIDENCE-REGISTER.md. The register defines rows for Q01–Q20 only; reuse and gap are stated inline here.
- [OWNER] Source designation, revision ranking and the comparison field are assignment additions. Fixtures deliberately include a developing snapshot and a completed replay that classify the same price differently. The returned comparison records the disagreement, while source designation determines which classification the report uses. No marker corpus, including holdout markers, enters the task.

## Boundaries

- [EXCHANGE] One ES point is 5000 cents per contract. The outright tick is 1250 cents per contract and the calendar-spread tick is 250 cents per spread. This task uses outright ticks and reports no monetary or spread quantities. [CME ES specification](https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs), as pinned in [BASELINE.md](../../BASELINE.md).
- [VENDOR] Vendor profile semantics are behavioural references. Source names, revision fields and timestamps are synthetic fixture semantics. Vendor wire formats and auction state outputs are outside the scored API.
- [OWNER] The API annotates the location of an observed price. There are no orders, positions or capital controls, so the task is non-risk-critical. Budget is 8192 candidate tokens and 300 seconds for grading.
- [EMPIRICAL] E01's capture coverage check reports that the recorded slice that day starts at 09:14 ET, leaving prior-day and earlier overnight data unavailable from that slice. The packet provides no paired traces for measuring vendor revision timing or chart-versus-replay error.
- [HYPOTHESIS] Any predictive use of location relative to prior value remains untested.
