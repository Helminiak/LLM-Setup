# Swarm and Hermes self-evolution scoreboard

Scope: [fleet modernization #29](https://github.com/Helminiak/hermes-supervisor-profile/issues/29). Existing testing matrix remains authoritative for prior model fixtures. This supplement keeps synthetic screens, package checks, live engineering qualification, and learning gains separate. Blank scores mean not run, not zero. This branch is review-only.

## Swarm: current residents, text-only screen

| Arm | Round 0 correct / elapsed | Round 1 correct / elapsed | Disposition |
| --- | --- | --- | --- |
| Basalt solo | 2/6 / 0.683 s | Not repeated | Below quality floor |
| GSQ solo | 5/6 / 6.321 s | 4/6 / 6.953 s | Quality comparison control |
| Basalt first → verified reject → GSQ | 5/6 / 3.767 s | 4/6 / 5.329 s | Screen lead; 9/12 at 31% less elapsed total vs GSQ |
| Mixed parallel, assignment A | 4/6 / 2.334 s | 2/6 / 3.116 s | Below matched quality |
| Mixed parallel, assignment B | 3/6 / 3.009 s | Not repeated | Below matched quality |
| Same-task peer evidence vs independent drafts | Not run | Not run | Next bounded swarm trial |
| Formal A: current two-worker baseline | Not run | Not run | Existing runner admission/isolated grader |
| Formal B: four Basalt, two per GPU | Not run | Not run | Supported GPU handover and rollback required |
| Formal C: two Basalt plus two GSQ | Not run | Not run | Supported GPU handover and rollback required |
| Qwen 3.8 Flash precision fallback | Not run | Not run | Include as a qualified comparator when eligible; no model deployment from this sheet |

[R0 receipts](https://github.com/Helminiak/hermes-supervisor-profile/issues/29#issuecomment-7861534470) · [R1 receipts](https://github.com/Helminiak/hermes-supervisor-profile/issues/29#issuecomment-7861638095). Do not extrapolate these six-item screens to production work per hour. No model training in these rounds.

## Charlie: isolated stages, then one full loop

| Stage | Pinned component | What must be proven | Verified result |
| --- | --- | --- | --- |
| C1 capture | Ryonakae `c952380c72e2dd32c6115b52a558d31979e6da4c` | One verified correction, replay dedup, provenance, no unrelated data export or live write | Source reviewed; runtime qualification pending |
| C2 proposal | Nous Research `d5e0fc6c2f11f0aa9b6be5f9315b1992e3272e35` | Explicit local route, one bounded artifact-only proposal; no `--apply`, same pinned model versus no/neutral skill control | DSPy/GEPA absent from inspected host environment; optimizer not run |
| C3 evaluation and release gate | ChillCodeForge `dd8fec4c214e65224a0c7aa9943d111de04637aa` | Independent frozen graders, reject regression/irrelevance, immutable candidate, rollback dry-run | Source reviewed; runtime qualification pending |
| C4 integrated loop | Existing Hermes orchestration; Hindsight supports recall only | Capture real correction, propose in isolation, compare fresh native-tool tasks, prove reduced recurrence | Not run under this campaign |
| Dojo P1 | `ee114e72e18b13d3aeb4b76a8d1ade0916972248` | Read-only telemetry can nominate failures; cannot grade or promote | Not run in trial; no auto-fixer |

[Exact upstream assessment](https://github.com/Helminiak/hermes-supervisor-profile/issues/29#issuecomment-7829232032) · [isolated candidate constraints](https://github.com/Helminiak/hermes-supervisor-profile/issues/29#issuecomment-7860028348).

## Rules for the queue

- Scope from GitHub before each dispatch and stage transition and at least every 15 minutes of active work. Verified progress to #29 at 30-minute checkpoints; no duplicating unchanged comments. Continue independent eligible work on HOLD.
- Record exact source/model/adapter/config, fixtures and grader IDs, run ID, first-pass and final accepted, failure recurrence, regressions, retries, wall time including review and rework, tokens/cache, memory, and evidence. Count accepted unique tasks only. No hidden answer leakage.
- Quality is a gate, then rank by accepted unique tasks per elapsed hour. Existing Charlie native-pilot criteria apply where relevant: ≥2 additional accepted cases, zero targeted recurrence, ≤20% overhead, and no regressions. Short smoke results cannot pass this gate.
- One bounded claim per distinct experiment. Reuse existing harness and failure families. Do not co-install the two overlapping plugins, modify production, swap under another lease, touch OFEB, or start paid inference, training, and external data uploads. No automatic promotion.
