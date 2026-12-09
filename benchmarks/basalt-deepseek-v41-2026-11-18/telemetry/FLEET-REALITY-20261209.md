# Fleet reality engineering checkpoint — 2026-12-09

PR #73 is a draft. Baseline repository commit `6cce61c`; deployed sidecar SHA-256 `d08b268fe77f383809c1cd32fbb62ccd0008cff2ec3ce86ed8b7040cd0c`. Production is unchanged. The tracked dashboard predates the deployed source; `fleet-reality.py` stages that deployed source plus candidate changes separately so its 70 existing tests remain valid.

## Confirmed causes and current state

- GPU 0: 25,374 MiB at current Basalt child PID 1924813, HTTP wrapper PID 1924728, port 19297. The deployed detector misses the Basalt binary and does not join child GPU allocation to its parent listener. Candidate read-only `--status` now reports Qwen4-35B-A3B-NVFP4.basalt on physical GPU 0.
- GPU 1: PID 1810394 on port 18999, model file Qwen4-35B-A3B-GSQ-RCO-IQ3_S with Pi Agent LoRA, alias `exp-local`. Candidate identifies file, alias, PID, port, fingerprint and physical GPU separately.
- MINI-PC: qualified Bonsai llama.cpp worker, PID 24316, port 5800, GTX 1080 Ti, actual Ternary-Bonsai-2.5-27B-PQ2_0.gguf. A controlled request completed with 32 delivered tokens. Candidate observed 32.1 and 32.2 TPS samples, then confirmed idle 0.0 TPS; approximate last-run average 28.963675 TPS and last-active timestamp survived candidate restart. That sampled estimate is not a native decode-duration measurement. Earlier display of 32 `generated_tokens` was only the last observed slot counter; code now requires a final confirmed counter before claiming an exact total. Authenticated remote polling and SQLite ingestion work. A 60-read soak had 58 online and 2 unavailable snapshots before collector rework; the revised six-second SSH frame wait gave 60/60 online over 30.21 seconds, maximum age 1.81 seconds. A direct remote stream independently returned 60/60 online frames, with maximum frame duration 4.453 seconds, confirming the former 2.5-second frame timeout as the intermittent collector defect.
- MacBook Air: host reachable, old llama.cpp endpoint :9931 absent (published 502), Ollama running with no loaded model. The superseding [2026-12-08 qualification decision](https://github.com/Helminiak/agent-infrastructure/issues/2#issuecomment-7506853729) admitted no Mac model as an engineering worker. The old registry entry is stale. No model was loaded or inference server changed for this dashboard task. Four-way live acceptance is blocked by the independent Mac worker qualification gate.
- Guarded RTX worker IDs currently expect `q35-gpu0` and `q35-gpu1`, but live llama-swap `/running` returned no ready models. The GPU 0 Basalt and GPU 1 `exp-local` servers are resident and independently attributed through process/backend telemetry; they are not proven ready under those guarded worker IDs. A simultaneous guarded-worker receipt is blocked without changing admission/configuration or bypassing the worker guard. No such change was made.

## Candidate and evidence

- SQLite raw 24-hour samples, 1-minute aggregates for 7 days, 5-minute aggregates for 30 days; exact model/config/session keys and durable request records. Polling-derived rates are separate from accepted output-token deltas. Confirmed idle stores 0; missing, offline and unavailable store null.
- Six linked windows, time and numerical TPS axes, combined and individual physical-device charts, visible gaps, selectable series, shared or individual scaling, compact model rows and hardware details. Historical series remain after unload and browser or candidate restart.
- MINI-PC collector uses the approved SSH route and reads the script over standard input. Windows rejected the earlier base64 command as too long after additional instrumentation; that transport is removed. Its identity scan has a six-second frame wait and model/process fingerprint cache. An aged sample retains last-known identity but has null current TPS and explicit stale state.
- Screenshots: `/home/joe/.local/state/codex/fleet-dashboard-before-20261209.png` (deployed baseline) and `/home/joe/.local/state/codex/fleet-dashboard-candidate-final-v6-20261209.png` (isolated candidate after request-tracker and hardware updates). The latter shows the 5-minute KPI summary and numeric/time axes; it is not a production deployment screenshot.
- Final-candidate simultaneous 20-second sample: production sidecar 1.31 CPU-s, 24,404 KiB RSS; isolated candidate 1.52 CPU-s, 36,280–36,368 KiB RSS. Observed delta +0.21 CPU-s (0.033 percentage points of 32-logical-CPU capacity) and about +12 MiB RSS. This is not a controlled inference-throughput comparison. File-backed synthetic 24-hour history with 172,800 rows used 46.66 MiB SQLite disk, 19,388 KiB process RSS and 74.19 ms cold summary; it is not a production throughput benchmark.
- Claude subscription read-only review of candidate `6562f21` returned **do not merge/deploy**. A subsequent review of `2c1e75e` found a Mac request-session reuse defect. Review of `c3b73c7` reproduced a delayed-frame stale TPS leak into the fleet headline and a residual Mac process-session race. The candidate timestamps stored samples at capture time, limits current fleet measurements to the same freshness threshold as host state, and leaves Mac request completions unavailable pending a synchronized backend adapter. The store includes the open rollup bucket in long-window charts and uses measured per-model peak rates. Exact-SHA Claude review of `5c43b15` passed the code gate, but flagged that a fresh prefill request was omitted from fleet active-request counts when TPS was unknown. That count now uses fresh slot measurements independently of TPS and labels incomplete coverage as a lower bound. This final code change requires re-review.

## Acceptance checklist

| Gate | State | Evidence / next action |
| --- | --- | --- |
| Baseline and root causes | PASS | This file and MAC-MINI-QUALIFICATION-20261209.md |
| GPU 0/1 live attribution | PARTIAL | Read-only status passed; concurrent generation not qualified |
| MINI live sampled history | PASS | Qualified request, restart receipt, 60/60 online status soak after SSH fix |
| Mac operational model | BLOCKED | No admitted engineering model under issue #2 |
| Durable model/request history | PARTIAL | Candidate SQLite, restart receipt, open-bucket and migration tests; full retention soak pending |
| Fleet KPI mathematical acceptance | PARTIAL | SQL aggregation/tests; simultaneous native-receipt cross-check pending |
| UI browser rendering | PARTIAL | Headless candidate screenshot and JS check; production screenshot pending |
| Full regression suite | PASS | Latest run: 101 Python tests plus JS UI check |
| Final monitoring overhead | PARTIAL | 20-second candidate versus production CPU/RSS sample; inference throughput comparison pending |
| Claude final review | BLOCKED | Review of older SHA rejected merge; re-review after rework |
| Mainline merge and production deployment | BLOCKED | Acceptance gates above |

Rollback for an eventual deployment: save the exact deployed script and user service unit, plus all new sibling assets and state DB files; restore the pinned script and restart only `llama-swap-reality.service` at a drained maintenance boundary. Do not alter inference services, memory limits or Hermes gateways. Never delete history as part of rollback without separate authorization.
