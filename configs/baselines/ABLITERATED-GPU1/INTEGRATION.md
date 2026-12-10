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
derivative); (2) `MemoryMax=20G` instead of 16G. That is a larger allowance, not a
behaviour change: the parent lane saturated its 16G cap (16G peak / 3.5G swap peak), while
this lane measured a 12.03 GB cgroup peak and 7.73 GB VmHWM, so the extra headroom was not
required by this run and costs nothing while unused.

Inherited and verified active at runtime, not just on the command line: MTP draft context
created against this file ("creating MTP draft context against the target model '<file>'"),
draft acceptance 0.76-0.96 with mean accepted length 2.5-2.9; shared BF16 PLE mapped as a
lazy mmap (no second copy on disk); native chat template with reasoning preservation;
exact token counts matching /tokenize.

## GPU1 ownership — one resident at a time

GPU1 has one resident. The standing owner is `gsq-lane-gpu1-mtp002.service` (:18999,
BASE-GSQ-002, fronted by QwenGuard on :19098). The abliterated lane is
`gsq-lane-gpu1-abliterated.service` (:18996) and it cannot run beside it.

- `ExecStartPre=/home/joe/bin/gpu1-lane-take.sh` requires three consecutive explicit idle
  readings from `/slots`, stops the standing lane, and waits until GPU1 really releases VRAM
  *and* carries no compute application (fail-closed, ≤90 s) before llama-server starts. A
  flock plus a claim file serialise every handoff; a claim held by another unit blocks the
  take until that unit's restore clears it. One residual race is documented and accepted: the
  only admission path for the standing lane is QwenGuard (:19098), which has no drain fence,
  so a request that arrives between the last idle reading and `systemctl stop` fails once and
  is visible in the llama-server journal. Production is restarted immediately afterwards.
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
`unloadTimeout: 300` covers the restore (52-62 s measured). The hold child stays attached
through `deactivating` as well, so llama-swap treats the model as stopped only after
ExecStopPost has handed GPU1 back. If llama-swap were to force-kill the hold child, the unit
keeps running under systemd; `systemctl --user stop gsq-lane-gpu1-abliterated.service` is then
the recovery step and ExecStopPost still restores production.

## Rollback (ordered, verified, fails loudly)

Fence admission first: while the llama-swap entry exists, a request can reload the lane, so the
entry is removed before anything is unloaded. Commands are chained so a failed check stops the
sequence instead of leaving a half-restored host.

```sh
BK=/home/joe/.config/llama-swap/config.yaml.bak-pre-abliterated-20261209T223618   # exact pre-change copy
test -f "$BK" && grep -q qwen4-35b-a3b-gsq-rco-iq3s-abliterated "$BK" && { echo "backup already contains the entry"; exit 1; }

# 1) stop accepting new loads: remove the entry, validate, reload llama-swap
cp "$BK" /home/joe/.config/llama-swap/config.yaml
/home/joe/.local/bin/llama-swap -config /home/joe/.config/llama-swap/config.yaml -validate
curl -s http://127.0.0.1:8080/v1/models | grep -c qwen4-abliterated && { echo "entry still advertised"; exit 1; }

# 2) unload/stop the lane; ExecStopPost restores production
systemctl --user stop gsq-lane-gpu1-abliterated.service
systemctl --user is-active gsq-lane-gpu1-abliterated.service   # expect inactive
systemctl --user is-active gsq-lane-gpu1-mtp002.service         # expect active
curl -sf http://127.0.0.1:18999/health                          # expect 200
test ! -e /home/joe/.local/state/inference-lane-lease/gpu1.claim

# 3) remove the Hermes registry entries (new sessions stop seeing it)
hermes -p hermes-supervisor config unset providers.codebreaker.models.qwen4-35b-a3b-gsq-rco-iq3s-abliterated
hermes -p hermes-supervisor config unset providers.codebreaker.models.qwen4-abliterated
```
The restore script clears the claim once GPU1's previous resident is gone and before it starts
the production unit, so a failed production start still leaves no stale claim; a start failure
writes `RESTORE-FAILED` in the lane state directory and ledgers `restore-failed`.

Removing `gsq-lane-gpu1-abliterated.service` and `/home/joe/bin/gpu1-lane-*.sh` is optional:
none is enabled at boot and the production lane does not reference them. Keep
`/home/joe/.local/state/inference-lane-lease/gpu1.lane.lock` — it is the shared flock inode;
deleting it while a transition runs would split the lock. The production lane and its unit were
never modified.

## Inherited optimisations — what the parent lane actually runs

The lane is not an independently tuned stack. The unit is *generated* from the parent unit by
`/home/joe/bin/render-gpu1-abliterated-unit.sh`: it copies the parent's ExecStart argv verbatim
and rewrites only the model path, the PLE/mmproj paths, the alias and the port, and drops
`--lora`. `--check` fails if the installed unit drifts from the parent-derived rendering, so a
future engine build or flag change in the production lane propagates by re-rendering instead of
being forked.

| optimisation | inherited | runtime evidence |
|---|---|---|
| custom build, SM120 CUDA, FA kernels, CUDA graphs | yes, same binary sha 3c95726a (72a780e) | libggml-cuda mapped in the server; journal reports CUDA graph reuse counts per request |
| Dec-7 MTP tensors + MTP drafting depth 2 | yes, patch applied once (pre-patch check confirmed the old head) | "creating MTP draft context against the target model '<abliterated file>'" + draft acceptance on every request |
| shared PLE n-gram embedding table, BF16 (production precision) | yes, symlinked, no second copy | /proc/<pid>/maps on the live lane: 39,063 MiB of the BF16 shard mapped file-backed, so it is a lazy mmap and not resident RSS (VmHWM 7.7 GB) |
| f16 KV cache, ctx 262144, single slot, no context shift | yes | journal: n_ctx_slot = 262144, kv_unified = 'false'; /props n_ctx 262144 |
| all layers on one GPU (-ngl 999, device CUDA0, split none) | yes | single compute app on GPU1 holding the full weights, ~25 GB |
| batch 2048 / ubatch 512, mmap + lazy mode | yes | same argv; lazy mmap visible as file-backed mappings rather than resident RSS |
| native chat template, reasoning xhigh | yes | journal: "chat template supports preserving reasoning, it is enabled by default" |
| prompt cache reuse | inherited (parent sets no --no-cache-prompt) | measured on :18996: an identical second request reported 41 of 45 prompt tokens cached |
| exact token accounting | yes | /apply-template + /tokenize equals usage.prompt_tokens |
| CPU affinity, thread count | parent sets neither; both run the default threadpool (n_threads = 8) | journal: "llama threadpool init, n_threads = 8" |
| ngram-mod speculative decoding | NOT inherited - not qualified and not used by the parent lane | no such flag exists in the parent unit or the campaign receipts |

PLE table vs ngram-mod: the PLE/Engram table is a 41 GB per-layer embedding shard passed with
`--ple`; it is model input, not a speculation mechanism. `--spec-type ngram-mod` would be a separate
n-gram draft source for speculative decoding. This build supports it, the production lane does not use it,
so it is not enabled here either - speculation comes only from MTP (draft-mtp, depth 2).
