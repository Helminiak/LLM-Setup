# Mac and MINI-PC telemetry qualification, 2026-12-09

This is read-only runtime evidence except for two bounded requests through the existing qualified MINI-PC worker transport. No service was restarted, model loaded/unloaded, setting changed, or credential printed.

## MacBook Air

Authoritative fleet registry `~/.hermes/registry/machines.json` and `docs/MACBOOK-AIR-WORKER-QUALIFICATION-20261130.md` specify `mac-air-local-coding-worker`, profile `local-coding-worker`, direct llama.cpp b12765 `local-qwen3.5-9b-heretic` Q8_0 at loopback `:9931/v1`, exposed through Tailscale Serve. The installed Q8_0 blob is the qualified bounded inference model. The profile is configured for persistent residence but recovery is a guarded manual command, not verified automatic startup. Autonomous engineering/tool execution and full-context accuracy remain unqualified. Ollama was documented as a residual app/helper auto-started by an earlier inspection; its launch agent was disabled in the qualification record.

Current Herdr connection to the Mac passed. Live process list showed no `llama-server`; local port 9931 refused connections, and the published `/v1/models` and `/health` each returned HTTP 502. Ollama `serve` was running on loopback 11434; `/api/tags` listed Qwen3.5 4B MLX nvfp4 and Heretic 9B Q8_0 GGUF, while `/api/ps` returned no loaded models. This is a **genuine outage of the qualified Mac inference endpoint**. Installed Ollama artifacts are not proof that Ollama is an authorized replacement route. The dashboard's `mac_sample()` calls `/v1/models` and then llama.cpp `/slots`; it correctly lacks a rate under this outage but should show a configured lane, endpoint offline, timestamp, and backend identity instead of omitting the lane entirely.

No Mac inference was submitted: the qualified endpoint was absent. Recovery must use the responsible Hermes workstream's guarded `heretic-serve-production` procedure after checking Mac memory and active engineering work. A Mac simultaneous-generation acceptance receipt is blocked until that recovery is qualified. No Ollama model was loaded or substituted.

## MINI-PC

Herdr connection passed. The live `llama-server.exe` PID 24316 listened on local port 5800. Its command line identified `Ternary-Bonsai-2.5-27B-PQ2_0.gguf`, `CUDA0`, 65,536 context, Q4_0 KV cache, metrics enabled, and alias `bonsai25-pascal-64k`; llama-swap also listened on 8080. The fleet registry's worker ID is `mini-1080ti`, with bearer authentication retained in the host-local ACL-protected secret file. The dashboard runs a host-local allowlisted Python probe through persistent SSH, collects `/running` and `/slots?metrics_only=1`, and transports sanitized samples to the 5090FE sidecar. The live dashboard API showed the MINI host online, its lane ID `bonsai25-27b-pascal/5800/24316`, and a 27.2 TPS sample before controlled testing.

Bounded worker receipt `fleet-reality-mini-20261209-01`: completed; actual response model `bonsai25-pascal-64k`; response `OK`. Receipt `fleet-reality-mini-20261209-02`: the model generated the requested number sequence through 46, but the transport marked acceptance failed because completion ended at its token limit. This is evidence of generation, **not** a successful engineering task. After that request, dashboard API reported MINI online and idle with three non-null trend points in the prior 60 seconds, peak 33.4 TPS and latest 30.8 TPS. Thus host-local counters, authentication, SSH collection, API ingestion, and transient trend retention operated during this request. The rate was derived from decoded-counter deltas, not independently reconciled against delivered output tokens.

The live trend timestamps were monotonic process-clock values (for example `68373.931490521`), not Unix timestamps. The browser's time labels therefore cannot be correct. The live server caps a series at 1,500 points and keeps only 15 minutes; it has no persistent store. A browser refresh can reuse process memory, but a monitoring-service restart would lose the samples. Last completed request TPS and last-active time are not retained. These defects explain why a real MINI sample may disappear or be rendered outside a meaningful selected wall-clock interval.

## Qualification status

| Gate | Mac | MINI-PC |
| --- | --- | --- |
| Host reachable | PASS | PASS |
| Qualified endpoint active | FAIL: :9931 absent, published route 502 | PASS: :5800 and swap :8080 |
| Loaded qualified model | FAIL: no llama.cpp process | PASS: Bonsai PQ2_0 resident |
| Controlled generation | BLOCKED by qualified endpoint outage | PASS for generation, with one complete and one length-limited receipt |
| Historical TPS in live API | BLOCKED | PASS in RAM for three post-request points |
| Correct wall-clock X-axis | BLOCKED | FAIL: monotonic timestamps |
| Durable history and last-run stats | BLOCKED | FAIL: not implemented in live sidecar |

No monitoring-service restart was attempted; the live sidecar proxies the production llama-swap UI and requires a drain/rollback procedure before a restart. No simultaneous four-lane acceptance was claimed.

## Monitoring overhead and recovery ownership

At the read-only measurement point, the production sidecar was PID 8422. Over 20.00 seconds, its `/proc` CPU time increased 0.94 seconds, or 4.7% of one CPU core (about 0.15% of the 32 logical CPU host's total capacity). RSS was 24,044 KiB at both endpoints. This is a single short sample under the observed live request mix, not a before/after overhead comparison or proof of inference performance neutrality. No candidate process was running and port 18081 refused connections, so candidate CPU/RSS and API validation are **NOT TESTED**. In particular, the candidate's expanded 24-hour in-memory trend cap needs an isolated load test before deployment.

The existing fleet startup/recovery workstream is [agent-infrastructure issue #2](https://github.com/Helminiak/agent-infrastructure/issues/2), whose S4 gate covers startup, heartbeat, recovery, and returning-machine convergence. The qualified Mac runbook is `docs/MACBOOK-AIR-WORKER-QUALIFICATION-20261130.md` in that repository's `commissioning/phase1` branch. The missing llama.cpp endpoint should be coordinated there; dashboard telemetry must still report the outage independently.
