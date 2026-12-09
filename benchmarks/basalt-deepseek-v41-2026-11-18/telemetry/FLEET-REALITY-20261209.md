# Fleet reality engineering checkpoint — 2026-12-09

PR #73 is a draft. Baseline repository commit `6cce61c`; deployed sidecar SHA-256 `d08b268fe77f383809c1cd32fbb62ccd0008cff2ec3ce86ed8b7040cd0c`. Production is unchanged. The tracked dashboard predates the deployed source; `fleet-reality.py` stages that deployed source plus candidate changes separately so its 70 existing tests remain valid.

## Confirmed causes and current state

- GPU 0: 25,374 MiB at current Basalt child PID 1924813, HTTP wrapper PID 1924728, port 19297. The deployed detector misses the Basalt binary and does not join child GPU allocation to its parent listener. Candidate read-only `--status` now reports Qwen4-35B-A3B-NVFP4.basalt on physical GPU 0.
- GPU 1: PID 1810394 on port 18999, model file Qwen4-35B-A3B-GSQ-RCO-IQ3_S with Pi Agent LoRA, alias `exp-local`. Candidate identifies file, alias, PID, port, fingerprint and physical GPU separately.
- MINI-PC: qualified Bonsai llama.cpp worker, PID 24316, port 5800, GTX 1080 Ti, actual Ternary-Bonsai-2.5-27B-PQ2_0.gguf. A controlled request completed with 32 delivered tokens. Candidate observed 32.1 and 32.2 TPS samples, then confirmed idle 0.0 TPS; approximate last-run average 28.963675 TPS and last-active timestamp survived candidate restart. That sampled estimate is not a native decode-duration measurement. Earlier display of 32 `generated_tokens` was only the last observed slot counter; code now requires a final confirmed counter before claiming an exact total. Authenticated remote polling and SQLite ingestion work; a 60-read soak had 58 online and 2 unavailable snapshots before collector rework.
- MacBook Air: host reachable, old llama.cpp endpoint :9931 absent (published 502), Ollama running with no loaded model. The superseding [2026-12-08 qualification decision](https://github.com/Helminiak/agent-infrastructure/issues/2#issuecomment-7506853729) admitted no Mac model as an engineering worker. The old registry entry is stale. No model was loaded or inference server changed for this dashboard task. Four-way live acceptance is blocked by the independent Mac worker qualification gate.

## Candidate and evidence

- SQLite raw 24-hour samples, 1-minute aggregates for 7 days, 5-minute aggregates for 30 days; exact model/config/session keys and durable request records. Polling-derived rates are separate from accepted output-token deltas. Confirmed idle stores 0; missing, offline and unavailable store null.
- Six linked windows, time and numerical TPS axes, combined and individual physical-device charts, visible gaps, selectable series, shared or individual scaling, compact model rows and hardware details. Historical series remain after unload and browser or candidate restart.
- MINI-PC collector uses the approved SSH route and reads the script over standard input. Windows rejected the earlier base64 command as too long after additional instrumentation; that transport is removed. Its slower first identity scan has a separate startup wait and model/process fingerprint cache.
- Screenshots: `/home/joe/.local/state/codex/fleet-dashboard-before-20261209.png` (deployed baseline) and `/home/joe/.local/state/codex/fleet-dashboard-candidate-20261209.png` (early isolated candidate). The latter predates request-tracker and hardware updates; capture a current screenshot before acceptance.
- Short simultaneous 20-second sample before the latest request-tracker changes: production sidecar 0.98 CPU-s, 24,044 KiB RSS; isolated candidate 1.19 CPU-s, 32,624–33,272 KiB RSS. Delta +0.21 CPU-s (0.033 percentage points of 32-logical-CPU capacity), +8.6–9.2 MiB RSS. Re-measure final candidate. In-memory synthetic 24-hour history with 172,800 rows gave 62.46 ms cold summary, 74,244 KiB process peak RSS; this is not a production throughput benchmark.
- Claude subscription read-only review of candidate `6562f21` returned **do not merge/deploy**. It identified rollup device-key collision, full raw 24-hour scans, MINI command/first-frame failures, premature exact token count, unavailable queue misreported as zero, and SQLite work inside global snapshot lock. Candidate rework and regression tests address these, but exact final commit requires re-review.

## Acceptance checklist

| Gate | State | Evidence / next action |
| --- | --- | --- |
| Baseline and root causes | PASS | This file and MAC-MINI-QUALIFICATION-20261209.md |
| GPU 0/1 live attribution | PARTIAL | Read-only status passed; concurrent generation not qualified |
| MINI live sampled history | PARTIAL | Qualified request and restart receipt; repeat 60-read soak after SSH fix |
| Mac operational model | BLOCKED | No admitted engineering model under issue #2 |
| Durable model/request history | PARTIAL | Candidate SQLite and restart receipt; retention and migration soak pending |
| Fleet KPI mathematical acceptance | PARTIAL | SQL aggregation/tests; simultaneous native-receipt cross-check pending |
| UI browser rendering | PARTIAL | Headless candidate screenshot; final UI/hardware screenshot pending |
| Full regression suite | PASS | Latest run: 93 Python tests plus JS UI check |
| Final monitoring overhead | NOT TESTED | Earlier 20-second sample predates final changes |
| Claude final review | BLOCKED | Review of older SHA rejected merge; re-review after rework |
| Mainline merge and production deployment | BLOCKED | Acceptance gates above |

Rollback for an eventual deployment: save the exact deployed script and user service unit, plus all new sibling assets and state DB files; restore the pinned script and restart only `llama-swap-reality.service` at a drained maintenance boundary. Do not alter inference services, memory limits or Hermes gateways. Never delete history as part of rollback without separate authorization.
