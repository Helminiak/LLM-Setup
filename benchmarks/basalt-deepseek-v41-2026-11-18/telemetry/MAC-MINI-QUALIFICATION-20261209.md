# Mac and MINI-PC telemetry qualification, 2026-12-09

This is read-only runtime evidence except for two bounded requests through the existing qualified MINI-PC worker transport. No service was restarted, model loaded/unloaded, setting changed, or credential printed.

## MacBook Air

The older fleet registry `~/.hermes/registry/machines.json` and `docs/MACBOOK-AIR-WORKER-QUALIFICATION-20261130.md` still describe `mac-air-local-coding-worker`, profile `local-coding-worker`, direct llama.cpp b12765 `local-qwen3.5-9b-heretic` Q8_0 at loopback `:9931/v1`. **This is superseded for worker admission by the [2026-12-08 FLEET-01 qualification closeout](https://github.com/Helminiak/agent-infrastructure/issues/2#issuecomment-7506853729): no tested Mac configuration qualified as an engineering worker; no worker admission, registry promotion, or persistent inference endpoint was accepted.** The retained Heretic Q8_0 blob and guarded launch command are rollback artifacts, not an authorized current production worker. Ollama is an existing installed service, not a qualified replacement; its tested 4B MLX configuration also failed the engineering screen.

Current Herdr connection to the Mac passed. Live process list showed no `llama-server`; local port 9931 refused connections, and the published `/v1/models` and `/health` each returned HTTP 502. Ollama `serve` was running on loopback 11434; `/api/tags` listed Qwen3.5 4B MLX nvfp4 and Heretic 9B Q8_0 GGUF, while `/api/ps` returned no loaded models. The dashboard's Mac collector still assumes the superseded llama.cpp route and reports telemetry unavailable. The truthful operational state is **no admitted engineering inference worker; old configured endpoint offline; Ollama online with no resident model**. It should not count the stale registry entry as an active configured engineering worker.

No Mac inference was submitted. The superseding FLEET-01 result does not authorize restoring the old Heretic endpoint or loading an Ollama model for engineering dispatch. A Mac simultaneous-generation acceptance receipt is blocked until a new configuration passes qualification and is admitted by the responsible workstream. No model was loaded or substituted.

## MINI-PC

Herdr connection passed. The live `llama-server.exe` PID 24316 listened on local port 5800. Its command line identified `Ternary-Bonsai-2.5-27B-PQ2_0.gguf`, `CUDA0`, 65,536 context, Q4_0 KV cache, metrics enabled, and alias `bonsai25-pascal-64k`; llama-swap also listened on 8080. The fleet registry's worker ID is `mini-1080ti`, with bearer authentication retained in the host-local ACL-protected secret file. The dashboard runs a host-local allowlisted Python probe through persistent SSH, collects `/running` and `/slots?metrics_only=1`, and transports sanitized samples to the 5090FE sidecar. The live dashboard API showed the MINI host online, its lane ID `bonsai25-27b-pascal/5800/24316`, and a 27.2 TPS sample before controlled testing.

Bounded worker receipt `fleet-reality-mini-20261209-01`: completed; actual response model `bonsai25-pascal-64k`; response `OK`. Receipt `fleet-reality-mini-20261209-02`: the model generated the requested number sequence through 46, but the transport marked acceptance failed because completion ended at its token limit. This is evidence of generation, **not** a successful engineering task. After that request, dashboard API reported MINI online and idle with three non-null trend points in the prior 60 seconds, peak 33.4 TPS and latest 30.8 TPS. Thus host-local counters, authentication, SSH collection, API ingestion, and transient trend retention operated during this request. The rate was derived from decoded-counter deltas, not independently reconciled against delivered output tokens.

The live trend timestamps were monotonic process-clock values (for example `68373.931490521`), not Unix timestamps. The browser's time labels therefore cannot be correct. The live server caps a series at 1,500 points and keeps only 15 minutes; it has no persistent store. A browser refresh can reuse process memory, but a monitoring-service restart would lose the samples. Last completed request TPS and last-active time are not retained. These defects explain why a real MINI sample may disappear or be rendered outside a meaningful selected wall-clock interval.

## Qualification status

| Gate | Mac | MINI-PC |
| --- | --- | --- |
| Host reachable | PASS | PASS |
| Admitted engineering endpoint active | NOT APPLICABLE: no Mac model admitted; old :9931 route 502 | PASS: :5800 and swap :8080 |
| Loaded qualified model | NOT APPLICABLE: no Mac engineering model admitted | PASS: Bonsai PQ2_0 resident |
| Controlled generation | BLOCKED pending new Mac qualification and admission | PASS for generation, with one complete and one length-limited receipt |
| Historical TPS in live API | BLOCKED | PASS in RAM for three post-request points |
| Correct wall-clock X-axis | BLOCKED | FAIL: monotonic timestamps |
| Durable history and last-run stats | BLOCKED | FAIL: not implemented in live sidecar |

No monitoring-service restart was attempted; the live sidecar proxies the production llama-swap UI and requires a drain/rollback procedure before a restart. No simultaneous four-lane acceptance was claimed.

## Monitoring overhead and recovery ownership

At the read-only measurement point, the production sidecar was PID 8422. Over 20.00 seconds, its `/proc` CPU time increased 0.94 seconds, or 4.7% of one CPU core (about 0.15% of the 32 logical CPU host's total capacity). RSS was 24,044 KiB at both endpoints. This is a single short sample under the observed live request mix, not a before/after overhead comparison or proof of inference performance neutrality. No candidate process was running and port 18081 refused connections, so candidate CPU/RSS and API validation are **NOT TESTED**. In particular, the candidate's expanded 24-hour in-memory trend cap needs an isolated load test before deployment.

The responsible workstream is [agent-infrastructure issue #2](https://github.com/Helminiak/agent-infrastructure/issues/2), including its [superseding Mac qualification result](https://github.com/Helminiak/agent-infrastructure/issues/2#issuecomment-7506853729). The 2026-11-30 Mac runbook and current registry are historical/stale for worker admission. Dashboard telemetry must report this configuration drift without promoting an endpoint.

With an isolated candidate now running on port 18081, simultaneous 20.00-second `/proc` samples measured production PID 8422 at 0.98 CPU seconds (4.90% of one core, 0.153% of 32-core host capacity), RSS 24,044 KiB unchanged; candidate PID 2024319 at 1.19 CPU seconds (5.95% of one core, 0.186% host capacity), RSS 32,624→33,272 KiB. This is an observed candidate-versus-production delta of 0.21 CPU seconds per 20 seconds (1.05 percentage points of one core, about 0.033 percentage points of host capacity) and +8,580 to +9,228 KiB RSS. The candidate API returned HTTP 200. This short simultaneous interval is not a throughput regression test or long-run memory-bound proof.

## Isolated candidate MINI-PC live request

After the candidate was restarted with request tracking, port 18081 reported MINI online, model `Ternary-Bonsai-2.5-27B-PQ2_0.gguf`, idle, and no last-run data. One bounded request through the existing qualified worker transport, ID `fleet-reality-mini-20261209-03`, completed with actual model `bonsai25-pascal-64k`, `finish_reason=stop`, and a short paragraph answer. No model switch or production service restart occurred.

The candidate API then reported `idle`, confirmed current `0.0` TPS, last-run average `28.963675` TPS, last-active Unix timestamp `1796837318.9578297`, one completed request, and a `generated_tokens` field of 32. A second API read retained these values. **Independent Claude review found the 32 was only the last observed slot counter and was not a proven final total.** The subsequent candidate correction makes `generated_tokens` null unless an idle counter confirms the final count; `observed_tokens` retains 32. The external worker receipt confirms 32 delivered output tokens for this request. The exact model/config trend series held recent nonzero points at 32.1 and 32.2 TPS; a separate older unknown-configuration series remained historical, so queries must inspect all series rather than just the first. A read-only SQLite inspection of the candidate's `/tmp` store showed `sample` and `rollup` tables and 5,685 sample rows at that moment; this alone does not prove restart recovery. The parent is performing the isolated candidate restart check separately. No browser screenshot or simultaneous multi-lane claim is made here.

A distinct bounded worker request, `fleet-reality-mini-20261209-04`, also completed with `actual_model=bonsai25-pascal-64k` and `finish_reason=stop`. The isolated candidate v2 SQLite request tracker recorded backend task `1543441` with a sampled last-run average of `29.417597691968684` TPS over `2.277548313140869` sampled decode seconds, `67` observed slot tokens, and `generated_tokens=null`. The nearby raw sample window held 28 MINI samples and a 33.4 TPS peak at Unix time `1796847106.287`. [Sanitized evidence](evidence/mini-request-04.json). The external task ID is absent from backend slots; matching these records by model and completion timing is an inference, not a proven request-ID join. These figures belong to `-04`, while the 28.963675 TPS figure above belongs to `-03`.

## Candidate MINI-PC telemetry soak

Sixty status reads over 61.39 seconds found MINI health `online` 58 times and `unavailable` twice. The configured model row was present in 58 reads and absent in two, while retained trend points grew from 180 to 275. For reads containing the model, `telemetry_at` age ranged 0.033–1.797 seconds. The two unavailable snapshots are a real coverage defect; this test does not identify whether they arose from SSH framing, the collector freshness cutoff, or the endpoint. A midpoint clock check through Herdr measured MINI time 0.585 seconds behind 5090FE with 0.216-second round-trip. This is a single clock sample, not a long-run drift bound. No inference was submitted during the soak.

Subsequent direct SSH probe evidence returned 60/60 online frames, with maximum frame duration 4.453 seconds. The collector had been killing the stream after a 2.5-second inter-frame gap. With its frame wait raised to six seconds and stale samples labeled separately from current TPS, a second 60-read API soak over 30.21 seconds returned 60/60 MINI host online and maximum telemetry age 1.81 seconds. Candidate `v5` SQLite history survived a process restart, and 1m, 5m, 15m, 1h, 6h, and 24h API windows returned data. A new bounded MINI request `fleet-reality-mini-20261209-05` was rejected by the existing worker transport with HTTP 429. It is **not** a completed inference receipt; no success or new TPS is claimed for it.
