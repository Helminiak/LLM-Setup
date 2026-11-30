# llama-swap live fleet monitoring

The existing llama-swap front door on loopback port 18080 serves the **What’s really running** tab. Its **What’s Running** inventory covers both 5090FE GPUs, MINI-PC, and MacBook Air. The **Tokens per second** table shows only models with a positive token-counter delta in the same active slot and task. A task’s first sample and a stationary counter produce no throughput row. Completion, a failed telemetry read, or a sample older than 2.5 seconds clears throughput. One backend spanning multiple GPUs occupies one row.

- **5090FE** uses llama-swap’s `GET /running` for managed model identity and loading/unloading states. It reads direct loopback llama.cpp or BASALT slot counters and uses NVIDIA process-to-GPU allocation. Independently launched inference servers are read directly.
- **MINI-PC** uses the existing MagicDNS SSH registration and a bounded, read-only host-local probe. The probe checks authenticated loopback `/running` and backend `/slots` and attributes the backend listener PID via NVIDIA compute processes. The existing bearer key stays on MINI-PC. A stalled stream expires locally. A read-only health check against the registry endpoint distinguishes a disconnected service from an unavailable SSH telemetry path.
- **MacBook Air** uses the registered MagicDNS worker endpoint for current model identity and slot state. The registered model’s identity matches the locally verified Metal-backed model. An unrecognized model reports unknown allocation. The Mac uses a standalone llama.cpp backend and has no swap-controller unload signal.

Monitoring never calls chat, completion, unload, or model-selecting proxy routes. The existing llama-swap interface continues to use its normal endpoints for user-initiated actions. The monitor samples at roughly 400 ms. Requests shorter than two usable samples may never produce a throughput row. For llama.cpp builds without an explicit slot phase, an active slot with zero decoded tokens is reported as prompt processing. The sampled rates are observations of token deltas over a short interval.

## Retired aliases and rollback inventory

| Alias or group | Disposition |
|---|---|
| `basalt-deepseek-v41`, `basalt-qwen38-flash-iq4-vision`, `basalt-qwen38-flash-q4kxl-vision` | Confirmed retired by the operator’s commissioning record. Hidden from the dashboard navigation and excluded from active monitoring. The original llama-swap definitions remain in the production catalog. |
| `commissioning-deepseek-128k`, `commissioning-gsq-coder-128k`, `commissioning-gyro-l-abl-128k`, `commissioning-signal-128k`, `tandem-context-65536`, `tandem-context-131072`, `tandem-context-262144` | Historical qualification aliases observed in the old throughput table. Removed with the historical-bucket implementation. No profile or weight cleanup was performed. |
| `deepseek-v41-flash-tandem`, `deepseek-v41-flash-tandem-128k-worker`, `deepseek-v41-flash-tandem-256k`, `deepseek-v41-flash-tandem-long-context` | Historical rows cleared. The registered or currently configured worker profiles remain eligible for monitoring whenever a genuine live runtime is observed. |

The original deployed monitor is retained at `~/.local/state/fleet-monitor-20261130/llama-swap-reality.before.py` on 5090FE. Its SHA-256 is `c19c1ba32f275129e77553ea3050e772dd4108a4dfaf22af482e0c7b03f76abd`. Git revision `56f2ffe` contains the same monitor source. The production model-config hash remained `cfdfde4c01b211077a5a2d495f5fb35255328f734dc59a112ff56c099ea3f048`.

To restore the previous monitor on 5090FE, use an idle window for the front door and restart only its monitoring unit.

```bash
install -m 755 ~/.local/state/fleet-monitor-20261130/llama-swap-reality.before.py ~/bin/.llama-swap-reality.restore
mv ~/bin/.llama-swap-reality.restore ~/bin/llama-swap-reality.py
systemctl --user restart llama-swap-reality
curl -fsS http://127.0.0.1:18080/_reality/status
```

The restored script does not use `~/bin/mini-runtime-probe.py`. Restarting the monitoring unit closes its dedicated SSH session. No rollback of llama-swap, worker configuration, or model weights is required.

## Acceptance evidence

The live browser showed each registered worker entering the throughput table during one bounded request, then disappearing while the model stayed loaded and idle. The four requests ended at the 256-token limit. The transport’s content checker reports that finish reason as a failure because it requires a natural stop. The monitoring acceptance assertions passed for all four requests.

| View | Evidence |
|---|---|
| Baseline and final idle inventory | [Before](evidence/before.png), [after](evidence/after-idle.png) |
| 5090FE | [GPU 0 generating](evidence/generating-gpu0.png), [GPU 1 generating](evidence/generating-gpu1.png) |
| Other hosts | [MINI-PC generating](evidence/generating-mini.png), [MacBook Air generating](evidence/generating-mac.png) |
| Offline, stale, lifecycle and distributed rendering | [Simulated states](evidence/simulated-states.png) |
| Assertions and live observations | [26 unit tests](evidence/unit-tests.txt), [browser and API observations](evidence/live-observations.json) |

The before and after screenshots were captured from the live dashboard and visually inspected using Chromium with DevTools. The native desktop-control host was unavailable. Offline, stale, loading/unloading, prompt-processing, and distributed cases were rendered from a fixture. Production hosts stayed connected and no model swap was induced for verification.

Run the monitor tests from this directory with `python3 -m unittest -v test_reality_basalt`. The tests require neither a GPU nor network access.

Upstream route and lifecycle references are [llama-swap’s slot API discussion](https://github.com/mostlygeek/llama-swap/issues/471) and [the /running endpoint discussion](https://github.com/mostlygeek/llama-swap/issues/61).
