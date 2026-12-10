# Qwen4-35B-A3B GSQ-RCO IQ3_S Abliterated — GPU1 optional lane

Classification: **OPTIONAL — SMOKE TESTED — NOT PRODUCTION DEFAULT**
Integrated 2026-12-09. Owner directive: abliterated model integration.

## Identity

| item | value |
|---|---|
| repo | onemunanoyo/Qwen4-35B-A3B-GSQ-RCO-Abliterated-GGUF |
| revision | 7fa0defa0eec9620f9cdefaedd4b66ba70be971f |
| upstream | ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF (mtp-patch 44ffdcf7) |
| file | Qwen4-35B-A3B-GSQ-RCO-Abliterated-IQ3_S-00001-of-00002.gguf, 16,613,949,728 B |
| sha256 as downloaded | 4b61840bd746f76176d1c3983635255c2310113927b10d747252972480cd1cd7 |
| sha256 in service | 91eb7c51ee4d7a0b69be254f7ae70799a5a76d31669f893fdd7cce90490fcbf2 |
| MTP patch | mtp-patch/20261207, payload 486,792,192 B sha256 05cb20f2…, 30 tensors in blk.40 |
| PLE table | symlink to /home/joe/models/gsq-iq3/ngram/Qwen4-35B-A3B-ngram-BF16.gguf (40,960,917,696 B, BF16, production precision) |
| vision | symlink to /home/joe/models/gsq-iq3/mmproj-Qwen4-35B-A3B-BF16.gguf |
| LoRA | none. Pi-Agent v3 is intentionally not loaded |

The patch was applied once. Its `--check` step and the post-patch SHA both confirmed the
file had the original Dec-7 MTP head before patching, so the patch was not applied twice.
`evidence/` holds the raw smoke-test artifacts and the lane scripts.

## Inherited production configuration (BASE-GSQ-002 lane, unchanged except two points)

Same binary, flags, context, KV type, batching, mmap/lazy mode, chat template, reasoning
effort, sampling and MTP depth as gsq-lane-gpu1-mtp002.service: build-sm120 llama.cpp
1.1.0-dev (72a780e), `-ngl 999 --device CUDA0 --split-mode none --ctx-size 262144
--cache-type-k f16 --cache-type-v f16 --flash-attn on --parallel 1 --batch-size 2048
--ubatch-size 512 --load-mode mmap --lazy-mode on --fit off --no-context-shift --jinja
--reasoning-effort xhigh --spec-type draft-mtp --spec-draft-n-max 2`.

Deliberate differences: (1) no `--lora` (owner decision, adapter not qualified on this
derivative); (2) `MemoryMax=20G` instead of 16G, because the parent lane reached its 16G
cap (16G peak / 3.5G swap peak). Measured here: cgroup peak 12.03 GB, VmHWM 7.73 GB, so
the 20G cap is headroom, not a behaviour change.

Inherited and verified active at runtime, not just on the command line: MTP draft context
created against this file ("creating MTP draft context against the target model '<file>'"),
draft acceptance 0.76-0.96 with mean accepted length 2.5-2.9; shared BF16 PLE mapped as a
lazy mmap (no second copy on disk); native chat template with reasoning preservation;
exact token counts matching /tokenize.

## GPU1 ownership — one resident at a time

GPU1 has one resident. The standing owner is `gsq-lane-gpu1-mtp002.service` (:18999,
BASE-GSQ-002, fronted by QwenGuard on :19098). The abliterated lane is
`gsq-lane-gpu1-abliterated.service` (:18998) and it cannot run beside it.

- `ExecStartPre=/home/joe/bin/gpu1-lane-take.sh` waits for an idle slot, stops the standing
  lane, and waits until GPU1 really releases VRAM (fail-closed, ≤90 s) before llama-server
  starts. A flock plus a claim file serialise every handoff.
- `ExecStopPost=/home/joe/bin/gpu1-lane-restore.sh` starts the standing lane again after any
  exit path: clean stop, load failure, crash, llama-swap unload or ttl expiry.
- llama-swap never spawns llama-server for this model. Its `cmd` is
  `/home/joe/bin/gpu1-lane-hold.sh`, which starts the unit and blocks while it is active, so
  systemd stays the only owner of the process and the GPU.
- Ledger of every transition: `/home/joe/.local/state/inference-lane-lease/transitions.jsonl`.

## Day-to-day use

```
# load + use through llama-swap (Hermes model selector uses the same endpoint)
curl -s http://127.0.0.1:8080/v1/chat/completions -H 'Content-Type: application/json' \
  -d '{"model":"qwen4-abliterated","messages":[{"role":"user","content":"hi"}]}'

# hand GPU1 back to the production lane
curl -s -X POST http://127.0.0.1:8080/api/models/unload/qwen4-35b-a3b-gsq-rco-iq3s-abliterated
```
Hermes (any profile whose provider is `codebreaker` → http://127.0.0.1:8080/v1) selects it as
`qwen4-abliterated` or `qwen4-35b-a3b-gsq-rco-iq3s-abliterated`. Verified one-shot form:
`hermes --cli -p hermes-supervisor --provider codebreaker -m qwen4-abliterated -z 'reply OK'`
returned the model's answer end to end (on-demand load included). Interactive: `/model` in a
session, provider `codebreaker` → `qwen4-abliterated`.

Idle unload is `ttl: 600`, so an unused lane returns to production after ten minutes.
`unloadTimeout: 300` covers the restore (measured 52-62 s).

## Rollback

```
systemctl --user stop gsq-lane-gpu1-abliterated.service
cp /home/joe/.config/llama-swap/config.yaml.bak-pre-abliterated-* /home/joe/.config/llama-swap/config.yaml
hermes -p hermes-supervisor config unset providers.codebreaker.models.qwen4-35b-a3b-gsq-rco-iq3s-abliterated
hermes -p hermes-supervisor config unset providers.codebreaker.models.qwen4-abliterated
```
Removing `gsq-lane-gpu1-abliterated.service` and `/home/joe/bin/gpu1-lane-*.sh` is optional:
none of them is enabled at boot and none is referenced by the production lane. The production
lane and its unit were never modified.
