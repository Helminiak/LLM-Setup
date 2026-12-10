# MacBook Air: engine routing, retention and long-context engineering result (2026-12-10)

Follow-up to the merged qualification (`docs/macbook-air-magnitude-qualification-20261209.md`,
PR #77). This records the integration work accepted by the owner on 2026-12-09: routing, a real
long-context engineering assignment, storage retention, and the operational state of the Mac worker.

## 1. Accepted disposition

- **Production default:** MLX `keXjos/Qwen3.8-9B-mlx-4Bit` on `:10240`, unchanged argv.
- **On-demand alternative:** Magnitude 0.3.24 with `empero-ai/Qwen3.8-9B-Distill-GGUF` Q4_K_M.
- **Low-priority batch option:** Magnitude Qwen4-35B-A3B NVFP4, not retained on disk.

## 2. Capability-aware routing without two models resident

`scripts/mac-engine-switch.sh` (installed at `~/agent-work/engine-switch.sh`) enforces the one-model
rule on the 16 GB host:

```
engine-switch.sh status      # pid and port for both engines
engine-switch.sh mlx         # stop Magnitude, start MLX on :10240, wait for /v1/models
engine-switch.sh magnitude   # stop MLX, start Magnitude on :10100, wait for /health
```

It refuses to start a second model: the target engine is started only after the other process has
exited and its port is down, with a 30 s exit wait and a 90 s readiness wait. Measured: `magnitude`
stopped MLX (pid 43550) and had Magnitude ready; `mlx` stopped Magnitude (pid 46425) and had MLX
ready on `:10240`, with `:10241` serving again immediately.

Routing policy applied per task, not by a resident proxy:

| task shape | engine |
|---|---|
| default agent work, tool loops, ≤32 k context | MLX (`custom:mlx`) |
| one-shot 32 k–64 k analysis, prefill-dominated, no tool loop | Magnitude (`custom:magnitude`) |
| batch reasoning where 15–20 min per task is acceptable | Qwen4-35B-A3B, on demand |

Both providers live in the isolated `macqualification` profile; the production `mac-air-worker`
profile is unchanged. Selection is `--provider custom:mlx|custom:magnitude` after `engine-switch.sh`
has established exclusivity. No gateway, proxy or second Hermes instance was added.
## 3. Long-context engineering assignment — exploratory, NOT qualified

Fixture generator: `scripts/gen_longctx_fixture.py` builds 40 chained modules (82,239 bytes of Python
plus an authoritative `SPEC.md` table) where exactly one module disagrees with the spec at step 27.
Two tests cover a mid-chain value and the final value. The assignment is to read the spec and modules,
fix only the mismatching module, run `python3 -m unittest discover -s tests -q`, and print DONE.

What actually happened:

| run | observation | preserved receipt |
|---|---|---|
| MLX, run 1 | at 3 min 48 s the tree held only the `step_27.py` fix and both tests passed; the wrapper then ended `completed:false, failed:true, "Connection error"` after 8 calls, 101,607 input / 5,884 output tokens | `ctx-mlx.json` (the failure). The fix, passing tests and 3m48s are session observations, not receipted |
| MLX, repeat | aborted at 12 min 26 s, no diff, host carrying 4.8 GB of swap left by the Magnitude attempt | n/a |
| Magnitude | stopped at 19 min 51 s, no diff, no output; swap had risen to 3.95 GB | none; `ctx-mag.log` is empty, so the timings and swap are session observations |

**Conclusion: no accepted long-context engineering comparison exists.** The MLX run solved the task, but
only its failure receipt survives and the fixture reset destroyed the diff; the repeat was invalid
because the host was out of memory
(6.1 GB swap file, 4.8 GB in use, model RSS down to 3.6 GB from 5.4 GB). The Magnitude run produced no
artifact. The retrieval ladder from the merged qualification remains the only long-context evidence.

**Routing consequence:** stay conservative. MLX remains the default because it is production-proven and
has the only observed solve; Magnitude remains suitable for one-shot 32–64 k analysis where no tool loop
is needed. A controlled rerun is deferred until the host has drained swap (or been rebooted), because
running it under memory pressure measures the swap file, not the engine.

## 4. Storage retention for the 45.58 GB package

- **Decision: do not retain the Qwen4-35B-A3B NVFP4 package on the MacBook Air.** It was downloaded
  once (`magnitude models pull magnitudedev/Qwen4-35B-A3B-GGUF`), measured, and removed. Retention cost
  45.58 GB against 228 GB of internal SSD and left 15 GB free while running.
- **Reproducibility:** pinned revision `8cc98e98b3d032819822cb24e6f1c3053e81af16`, four file names and
  sizes (22.13 + 21.76 + 0.79 + 0.90 GB), and the one-command restore above. The Arm A 9B model
  (5.8 GB, sha256 `df13d660…`) **is** retained because it is the on-demand alternative.
- Current free space after cleanup: 55 GiB. No model directory was left behind except Magnitude's
  256 MB cache skeleton.
## 5. Mac worker availability

The MLX engine is back in service (pid 50376, `:10240`, tunnel `:10241` answering). Engineering
assignments ran through the isolated `macqualification` profile during this session.

**Blocker found on the production profile:** `HERMES_HOME=.../mac-air-worker hermes -z "..."` exits
with `context_overflow` (“conversation has grown too long”) although `hermes prompt-size` measures
12,780 tokens of system prompt plus tools against `context_length: 32768`, and `sessions list` is
empty. The stale conversation is held by that profile's running gateway, not by a stored session file.
The gateway was **not** restarted (shared service; needs owner approval). Until it is cleaned, Mac
assignments should use `macqualification`; the production route is otherwise healthy at the model
endpoint.

## 6. Adjacent lanes

- **Codex configuration (fixed):** `~/.codex/config.toml` now pins `model = "gpt-6.1-sol"`, which the
  ChatGPT subscription serves. Verified with a fresh `codex exec` returning `CODEX_OK`; no metered API
  fallback was used. The prior `gpt-6.2-sol` returned `model_not_found`.
- **Frontier cron reconciliation:** documented on issue #36. The 07:05 job is a zero-model pin sensor
  (four GETs, no dispatch); the daily frontier ledger stays #36 and LoRA intelligence stays on
  `research/qwen4-lora-intelligence` (PR #39). No second crawler, no duplicate download.
- **GPU0 Magnitude vs Basalt:** not started. Basalt 0.7.1 is serving `:19297` with 25.4/32.6 GB VRAM;
  there is no Magnitude install or Qwen4 GGUF on the 5090 host, and a 43.9 GB download plus an
  exclusive GPU window would displace production. Recorded as blocked on production ownership, not on
  capability.
- **GPU1 Mixed-GGUF Q4 PLE:** no matching artifact exists locally. Closest prepared files are
  `Qwen3.8-Flash-Next-PLE-IQ4_NL` (28.8 GB) and `Qwen4-35B-A3B-UD-Q4_K_XL` (24.7 GB). GPU1 continues
  to serve BASE-GSQ-002 (patched foundation `4177fa74`) on `:18999` behind QwenGuard `:19098`; no
  service was touched.
- **MINI-PC (Pascal):** GTX 1080 Ti 11 GB, driver 582.78, serving Ternary Bonsai 2.5 27B PQ2_0 on
  `:5800` with 64 k context, CUDA0, 99 GPU layers, q4_0 KV, flash-attn, API key enforced (401 without
  one). The Pascal path is operational; the llama-swap entry `bonsai25-27b-pascal` remains aliased for
  Hermes.

**Preserved:** BASE-GSQ-002.1 evidence and both production lanes were left running untouched; no model
was reloaded, no service restarted, no HOLD bypassed.
