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
| Same-task peer evidence vs independent drafts | Not applicable | Both 3/4; peer 5.210 s / independent 4.295 s | Sending the draft did not improve accuracy; 21.3% slower on this screen |
| Formal A: current two-worker baseline | Not run | Not run | Existing runner admission/isolated grader |
| Formal B: four Basalt, two per GPU | Not run | Not run | Supported GPU handover and rollback required |
| Formal C: two Basalt plus two GSQ | Not run | Not run | Supported GPU handover and rollback required |
| Qwen 3.8 Flash precision fallback | Not run | Not run | Include as a qualified comparator when eligible; no model deployment from this sheet |

[R0 receipts](https://github.com/Helminiak/hermes-supervisor-profile/issues/29#issuecomment-7861534470) · [R1 receipts](https://github.com/Helminiak/hermes-supervisor-profile/issues/29#issuecomment-7861638095). Do not extrapolate these six-item screens to production work per hour. No model training in these rounds.

## Charlie: isolated stages, then one full loop

| Stage | Pinned component | What must be proven | Verified result |
| --- | --- | --- | --- |
| C1 capture | Ryonakae `c952380c72e2dd32c6115b52a558d31979e6da4c` | One verified correction, replay dedup, provenance, no unrelated data export or live write | 28 outcome-observer component tests PASS; actual Hermes capture/replay not run |
| C2 proposal | Nous Research `d5e0fc6c2f11f0aa9b6be5f9315b1992e3272e35` | Explicit local route, one bounded artifact-only proposal; no `--apply`, same pinned model versus no/neutral skill control | 5 pair-gate tests PASS; DSPy/GEPA import and CLI PASS; local optimizer not run |
| C3 evaluation and release gate | ChillCodeForge `dd8fec4c214e65224a0c7aa9943d111de04637aa` | Independent frozen graders, reject regression/irrelevance, immutable candidate, rollback dry-run | 4 holdout gate tests PASS after isolated dependency install; live release workflow not run |
| C4 integrated loop | Existing Hermes orchestration; Hindsight supports recall only | Capture real correction, propose in isolation, compare fresh native-tool tasks, prove reduced recurrence | Not run under this campaign |
| Dojo P1 | `ee114e72e18b13d3aeb4b76a8d1ade0916972248` | Read-only telemetry can nominate failures; cannot grade or promote | Not run in trial; no auto-fixer |

[Exact upstream assessment](https://github.com/Helminiak/hermes-supervisor-profile/issues/29#issuecomment-7829232032) · [isolated candidate constraints](https://github.com/Helminiak/hermes-supervisor-profile/issues/29#issuecomment-7860028348).

## Rules for the queue

- Scope from GitHub before each dispatch and stage transition and at least every 15 minutes of active work. Verified progress to #29 at 30-minute checkpoints; no duplicating unchanged comments. Continue independent eligible work on HOLD.
- Record exact source/model/adapter/config, fixtures and grader IDs, run ID, first-pass and final accepted, failure recurrence, regressions, retries, wall time including review and rework, tokens/cache, memory, and evidence. Count accepted unique tasks only. No hidden answer leakage.
- Quality is a gate, then rank by accepted unique tasks per elapsed hour. Existing Charlie native-pilot criteria apply where relevant: ≥2 additional accepted cases, zero targeted recurrence, ≤20% overhead, and no regressions. Short smoke results cannot pass this gate.
- One bounded claim per distinct experiment. Reuse existing harness and failure families. Do not co-install the two overlapping plugins, modify production, swap under another lease, touch OFEB, or start paid inference, training, and external data uploads. No automatic promotion.

## First overnight checkpoint

- Same-task peer draft handoff, 4 synthetic cases, matched two model requests per case: **3/4 in 5.210 s / 1,244 completion tokens** vs independent verified drafts **3/4 in 4.295 s / 1,147 tokens**. No accepted answer rescued by the peer draft. GPU PIDs unchanged. One-way draft sharing is not evidence for or against a trained shared-board swarm. Evidence SHA `2b36ab8814e815db68fb3d66a38d00e63ff2da14c0486f418332947ba3621918`.
- Pinned Charlie component checks: disposable extracted source, no-network/read-only sandbox, no install or live service touch. C1 `tests/test_outcome_observer.py`: 28 passed; C2 `tests/core/test_pair_gate.py`: 5 passed; C3 `tests/unit/test_holdout_gate.py`: zero, import path corrected once, then isolated Python lacked Pydantic. Combined initial receipt `ddd337b1142a474a62014f7f3d048d1618003f391c1c35ad3ee6fa761fa03e09`; C3 follow-up `719375048fde4e5b114c8f6ec69e3d5bf4c5c7a1a313796fdfd1f1df2136345e`. These are component tests only, not proof of learning gains. Next reuse a compatible existing isolated env or stage only minimal pinned dependencies without production writes.

## Dependency correction and engineering comparison order

Owner directs full measured comparison of resident two-worker baseline, four Basalt (two per GPU), and mixed two Basalt plus two GSQ, then the existing matched engineering fixtures and ranked results as part of Charlie. Run a separate Qwen 3.8 Flash independent-review arm only once safe and eligible; Basalt and GSQ are both Qwen4 configurations, not independent model families. Show shared failures, unique accepted tasks per elapsed hour, reviewer and retry burden, memory/context gates, and token costs before ranking.

- C3 isolated Pydantic **2.14.4**, core 2.50.5 and companion dependencies installed with a wheel hash lock. Re-ran exact ChillCodeForge pinned holdout gate offline: **4 passed in 0.27 s**. Lock SHA `41dddf7bb7715f62bbd2f2befce76ed58e8cb9e50eaf0b2ef1f492050e08864a`; receipt SHA `1de89a895b0e85a9b31841107b23146fbab5f328f977bc80c666ae6ff782a5f3`. No production writes.
- Separate C2 isolated DSPy **3.5.1** and GEPA **0.1.4** installed and import/optimizer CLI help verified offline. Lock SHA `e9fe1f185ab53bf13e818c969c6a3c2bad244e943318f8df0ca4dec8b1621dd0`; receipt SHA `4da35f61d14612ee7003586886019dae8dc87c6d342ef3e0048479d226fcb1e3`. This removes the dependency blocker, not the local model admission/native tool-grader gates. No optimizer or model invocation yet.

## 2026-12-19 05:31 ET — Charlie GPU optimization pilot

| Track | Execution | Result | Disposition |
| --- | --- | --- | --- |
| Charlie / Nous GEPA | One actual isolated Basalt 0.9.0 Qwen4 GPU0 eval, exact upstream `d5e0fc6c`; 2 train / 1 validation / 2 reserved holdout; 8.689 s optimization | Optimizer subsample 1/3 → 2/3; validation tied 1/1; returned baseline byte-for-byte | **NO_CHANGE**. Holdout not scored, no production skill changed, normal GPU0 restored, GPU1 untouched. |
| Delta / formal matched engineering A/B/C | Separate from this synthetic optimizer result | **Not run** | Prioritize current two-worker A first; proceed to four only after lease, runner admission, and independent grading qualify. |
| Bravo / Hindsight | Tagged 1.3.3 API/client/embed and 2.0.0 plugin across the four active fleet profiles | **Verified live** | Keep rollback and monitor health; no dependency on Bravo for scoring Charlie. |

Evidence: [Charlie GPU receipt](https://github.com/Helminiak/hermes-supervisor-profile/issues/29#issuecomment-7865447312) · [Bravo rollout receipt](https://github.com/Helminiak/hermes-supervisor-profile/issues/29#issuecomment-7865365134). No Codex or Claude usage. Do not infer accepted engineering tasks/hour or a holdout improvement from this pilot.

## 2026-12-19 05:54 ET — Four-Basalt capacity and first real fixture

| Measure | Verified result | Decision |
| --- | --- | --- |
| Local setup | Basalt 0.9.0, one model per RTX 5090 and two slots per GPU. Four active in the same sample, four short answers correct, 0.560–0.611s each. Both servers report 131072 configured per slot. | **Capacity smoke PASS**, not a long-context or throughput qualification. Thirty-minute stage only; incumbent restore armed. |
| One real engineering fixture | Frozen `num-half-even`; four deterministic same-model runs, byte-identical candidate, all 6/8 against the independent sandboxed checker. **Zero accepted artifacts**, 1.522s including grading. | **FAIL**, no baseline move. One unique task, not four. Formal A/B/C remains unranked. |
| Charlie learning input | Binary-float expansion was mistakenly used for a decimal half-even contract; independent check caught two ties. | Record as a **proposed lesson only**. Compare on fresh unseen ties and nearby non-ties with no-skill/neutral/candidate; do not apply or claim gain. |
| Cost | No Codex/Claude calls. | Let repeatable checks reject first; reserve independent paid review for high-impact issues the local workflow cannot resolve. |

[Four-slot receipt](https://github.com/Helminiak/hermes-supervisor-profile/issues/29#issuecomment-7865694677) · [Actual numeric result](https://github.com/Helminiak/LLM-Setup/issues/83#issuecomment-7865720917).

## 2026-12-19 05:58 ET — Evidence-first correction

| Approach | Independent result | Decision |
| --- | --- | --- |
| Four identical, independent attempts | All 6/8, byte-identical, zero accepted; 1.522s incl. grading | Reject. |
| Defender, challenger, skeptic and integrator pass | Integrated 6/8; first fresh extension 8/10 for both old/new; 5.218s incl. grading | Critique alone changed wording, not correctness. |
| One executed counterexample and rebuttal | Open discriminator 0/1 → 1/1, original 6/8 → 8/8, separate fresh extension 9/10 → 10/10; +1.570s incl. grading | Accept this isolated specimen only; no baseline, production or skill change. |

[Evidence receipt](https://github.com/Helminiak/LLM-Setup/issues/83#issuecomment-7865788304). Combined collaboration/correction 6.788s, one unique accepted specimen. No paid inference or reviews. The useful difference was executing a distinguishing test and making its result the handoff, not merely giving identical models different role names. Not a full A/B/C ranking or native learning qualification.

## 2026-12-19 06:04 ET — Harder engineering screen

| Frozen task | First attempt | Verified disposition |
| --- | --- | --- |
| Concurrent latest-contribution aggregator (`eng08-concurrency`) | **35/35** | Accepted first pass; public concurrency/invariants also passed. |
| Exact fixed-point statistics (`eng07-numeric`) | No grade: incomplete code at 2,500 completion tokens. | Same prompt/model with limit 6,000 finished at 4,940; exact artifact then scored **56/56** without editing it after allowing a harmless literal export in the precheck. Public probe also passed. |

**1/2 first-pass, 2/2 final.** Failures were completion budget and a harness precheck false positive, not detected mathematical errors. Freeze the attempt budget before any matched comparison; distinguish syntax, precheck, grader and correctness failures. [Detailed receipt](https://github.com/Helminiak/LLM-Setup/issues/83#issuecomment-7865867047). Not a matched A/B/C ranking, no Codex or Claude and no production changes.

## 2026-12-19 06:13 ET — Four-worker baseline and lesson transfer

Four Basalt 0.9.0 local request lanes (two per RTX 5090) ran 16 stateless requests on eight fresh deterministic numerical tasks. Each arm used identical model, generation cap and scoring, with alternating arm order on each GPU. The only prompt difference was the short proposed lesson. Both slots on both GPUs were observed active in all four waves; overall wall time was 9.516 s. No paid inference or production change. The expectations were frozen before dispatch (manifest SHA-256 `9c1b564b541b1f8b1472d5be861f27cf244d25254c0efce6f9c0eea01fcc616e`).

| Measure | No-lesson baseline | Lesson added |
| --- | ---: | ---: |
| Decimal target probes (4 tasks) | 32/32 | 32/32 |
| Exact binary64 controls (2 tasks) | 14/16 | 11/16 |
| Unrelated numerical controls (2 tasks) | 16/16 | 16/16 |
| **Overall probes** | **62/64** | **59/64** |
| Full-score tasks | 6/8 | 6/8 |

**Reject this lesson as a general prompt addition.** No new acceptance and three fewer correct control probes. This was a numeric-answer transfer screen, not a native skill activation, code benchmark, model promotion, or fleet throughput ranking. Preserve the original verified correction as case evidence. To try a revised lesson, gate it to an explicitly verified decimal-text code contract and use new task/code fixtures with a separate grader and unaffected binary64 controls. Do not tune or promote against this same set.

## 2026-12-19 06:17 ET — Four-worker collective retest on frozen engineering fixtures

| Existing fixture | Independent author | After peer challenge and integration |
| --- | ---: | ---: |
| ENG07 exact fixed-point statistics | 56/56 | 56/56 |
| ENG08 concurrent aggregator | 35/35 | 35/35 |
| **Total** | **91/91; 2/2 accepted** | **91/91; 2/2 accepted** |

All four Basalt lanes were observed active together. Two independent author/challenger pairings followed by two integrator calls, unchanged frozen graders, and no frontier use. Initial invalid scores were harness problems: the sandbox did not present the raw response at the grader's expected path, and the precheck rejected two specific harmless type-name expressions in errors. Regraded the same artifacts; no inference replay, test edits, or production change. Six local requests consumed 17,976 prompt-plus-completion tokens, of which 7,056 were integrator calls; the two author calls alone used 6,834. Role run including initial grading was 11.848 s; not a matched throughput estimate.

Both arms also passed fresh public challenges: very large exact statistics and genuine negative-half zero, detached snapshots and both arrival orders for event ties. The referee corrected the worker's sign on its proposed zero example before running it. The concurrency integrator returned byte-identical code; statistics code changed but earned no added points. **Use the cheap passing solo result for these cases; reserve the four-role route for an executed failure or substantive disagreement.** Not formal A/B/C acceptance. Evidence receipt SHA-256 `4fa3bfa9608a0deb467b103a608e781e2cc1652a70a304208cee2278d690a1b1`; pinned fixture `69e754eb956ac610472d8b42e1ef5c1061578cb9` and grader checkout `7bef6bcd1a016ec36faa88d95dd237d542011f47`.

## 2026-12-19 06:29 ET — Broken-input / held-out / equal-budget workflow screen

Existing ENG07 and ENG08 negative controls, known-good controls and frozen graders. Same resident local Basalt for both arms; the four roles were serialized after the temporary four-slot stage ended. Alternated arm order across tasks. Matched caps: 8,500 total allowed completion tokens and 75 seconds per task/arm; recorded actual spend below. The grader and separate held-out checks were not shown to the model. No paid calls, model reload, service change, or production promotion.

| Fixture | Known-bad score and executed falsifier | Solo repair | Four-role repair |
| --- | --- | --- | --- |
| ENG07 exact statistics | **51/56**; rounding mean of 4 and 5 to zero places returned 5, not 4 | **56/56**; discriminator and unseen checks pass | **56/56**; discriminator and unseen checks pass |
| ENG08 concurrent aggregator | **34/35**; forced overlapping duplicate returned two acceptances, not one | **35/35**; discriminator and unseen checks pass | **35/35**; discriminator and unseen checks pass |

Both known-good controls passed their own discriminator and all frozen tests. The ENG08 discriminator instrumented the supplied lock and forced the two arrivals before either could acquire it; the uninstrumented held-out check uses public APIs and separate cases. The ENG07 held-out panel covers signed ties, large exact arithmetic, non-tie behavior, iterator and validation controls.

| Workflow | Accepted | Actual wall including checks | Completion tokens | Prompt + completion tokens |
| --- | ---: | ---: | ---: | ---: |
| Solo plus grader | 2/2 | 2.898 s | 1,292 | 2,953 |
| Proposer + challenger + verifier + integrator | 2/2 | 9.057 s | 4,460 | 13,292 |

**Decision:** preserve solo-first routing. On these two repairable defects, four roles added no accepted fixes and used 4.5× the tokens. Serialized timing is a workflow-cost observation, not a four-GPU concurrency result or a formal A/B/C ranking. Next use independent harder defects where solo has actually failed, plus routine passing controls; do not select only wins or extrapolate from two cases. Report SHA-256 `76819e0d7849027b03286ec7bc1c3e19059925935af1fd7171a904362978c165`; pre-run manifest `80ec6a1333cb3283d056816bac7e72e0f0966bfe2b479c200f2a44f3ae5cd71f`.

## Production work ROI ledger (work products, not model promotion)

Use one record per work batch, linked to exact GitHub scope and independently verified artifacts. Track distinct accepted artifacts, first-pass valid drafts, retries, local prompt-plus-completion tokens, paid review usage, and elapsed time from assignment to acceptance. Use `accepted artifacts / elapsed hours` for delivery and `accepted artifacts / observed active GPU-hours` for compute efficiency only when the denominator is measured. A row in a spreadsheet, model request, or retry is not an additional accepted task.

Track each physical GPU separately: active or leased with measured work, idle with an eligible queue, idle with no eligible work, blocked by a gate, restoring, or unobserved. Record start and end of observed work, and separate model load/lease time from observed inference. Do not interpolate utilization from 30-minute point samples. When an idle lane has useful nonconflicting work, fill it; otherwise log why and do not run duplicate benchmarks or break a hold just to increase utilization.

| Batch | Accepted / output | First pass / second pass | Local tokens | Paid calls | GPU evidence |
| --- | --- | --- | ---: | ---: | --- |
| Four-worker owner matrix update (Dec 19 06:39 ET) | One verified CSV work product, seven evidence rows; README linked from draft PR #84 | 2/4 valid on first pass; 2 cap-truncated assignments recovered on the restored local route | 14,972 | 0 | Both GPUs sampled with two concurrent active slots; full active GPU-hours and end-to-end utilization not measured. Incumbent GPU routes restored. |

[Batch receipt and verification](https://github.com/Helminiak/hermes-supervisor-profile/issues/29#issuecomment-7866303786). No rating or production changes inferred from evidence ingestion.

**GOLF real engineering, 06:45 ET:** [Bridge draft PR #54](https://github.com/Helminiak/rithmic-nt8-bridge/pull/54), one verified reviewable fix. The original copied stale files and could not restore a removed directory after timeout; corrected patch passed all three isolated regressions. Two resident GPU lanes handled implementation and independent challenge, 2/2 initial responses complete, 4,801 local prompt-plus-completion tokens, zero paid calls. Individual worker request walls 1.662s/3.367s, not GPU busy time or end-to-end cycle time. No merge, native acceptance or deployment. Independent exact-SHA and Windows gates remain.

## 2026-12-19 06:52 ET — Compact evidence handoff A/B

Six new real project receipt tasks, two in-use resident local model routes, matched model/temperature/cap/acceptance within each pair and counterbalanced order. Verbose handoff **3/6, 5,213 tokens**; compact handoff **5/6, 3,077 tokens (41.0% fewer)**. No lost accepted case; neither arm passed the mixed optimizer/validation receipt. Sum of request elapsed times 10.782 vs 5.267 s, not distinct GPU busy time or end-to-end production work. No paid calls. [Use compact receipts in routine experimental work](https://github.com/Helminiak/hermes-supervisor-profile/blob/b5a3dd180ab9e88cffed42216e67a130dc76e7f6/experiments/collaborative-engineering-roi/QUALIFICATION.md) and require source verification, not automatic acceptance, especially for mixed cohorts. No production change or model installations.
