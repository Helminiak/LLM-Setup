# TANDEM-5090FE commissioning — 2026-11-29

Status: **Operational for the tested experimental workloads**. The dedicated
DeepSeek Hermes profile defaults to 128K Engineering and offers 256K Extended.
Existing production defaults and agent assignments are preserved. Full engineering
accuracy, selected/executed expert equality and ROI qualification remain open.

## Engineering-worker context requirement (owner correction)

96K is the minimum useful worker context. 64K is only the Hermes admission
floor. Earlier 8K smoke results establish preliminary startup/API behavior,
not worker qualification. The current screen tests 262144, 131072, then 65536
in that order, with a conditional 98304 test if needed. Actual near-full
engineering-record retrieval and arithmetic must complete; a context setting,
startup success, or successful short request is insufficient.

The isolated `context_ladder.py` uses the pinned engine and original checkpoint,
FP16 KV, exact tail-skip policy, fixed 24GiB total expert cache, logical batch512,
and context-scaled physical batches128/256/512. This replaces the previous
auto-cache filling that left insufficient long-context prefill workspace.
`run_long_context.sh` stages the corresponding worker candidate with an enforced
96K lower bound; it is not applied to live llama-swap by this test.

Two initial conservative workspace trials established 256K startup and small
compute success, but were stopped before wasting hours on inefficient small
batches. Their partial evidence remains separate. The final fixed-configuration
run allows actual prompt completion before moving down the ladder. Results are
under `evidence/context-final-halving-20261129/`; all three contexts passed the actual prompt test. See
[CONTEXT-RESULTS.md](CONTEXT-RESULTS.md) for measured results and open gates.

## Selection and fidelity gate

- Engine: tandem.cpp v0.5.2, commit
  `8d077f9fac33cc5f5646c56115d956fb260e4090`, pinned to llama.cpp
  `f5222f25c` (build 11962).
- Model revision: `ISTA-DASLab/DeepSeek-V4.1-Flash-1017-GSQ-RCO-GGUF`
  `65d53bc8be65123e255ff02f3ded958b6dbf54fd`.
- Selected checkpoint: complete IQ2_XXS backbone plus the shared IQ4_NL Engram
  shard, 248,834,257,920 bytes (248.84 GB; 231.74 GiB).
- Published identity: 763.2B parameters, 384 routed experts, native top-6,
  40 blocks, 1,048,576-token context metadata. This campaign performs no
  pruning, requantization, expert substitution, or router rewrite.
- The model card reports IQ2_XXS as the recommended operating point and the
  only release variant matching the base model's reported AIME25, GPQA-Diamond,
  and LiveCodeBench v6 task average. IQ2_XS is larger but has the same parameter
  count and slightly lower reported task average, so it was not downloaded.
- tandem.cpp v0.5.2 explicitly supports DeepSeek-V4.1 and store-mode models
  larger than RAM. Its hybrid path routes first, then executes cache misses by
  CPU or upload; unsupported CPU quant types upload instead of being omitted.
  `LLAMA_MOE_TAIL_SKIP=0` explicitly disables the documented approximate mode.

The only open tandem.cpp PR (#5) is based on v0.5.1, conflicts with v0.5.2,
and changes cold prefill reads. Upstream reported correct synthetic behavior
but 30–40% worse measured cold prefill with coalescing. It is excluded.

## Hardware and storage

- CPU/RAM: i9-13900K, 61 GiB visible RAM, 64 GiB configured swap.
- GPUs: two RTX 5090 FE, 32,607 MiB each, driver 595.99.02. Both negotiate
  PCIe Gen5; GPU0 is x8 and GPU1 is x4. They share a PCIe host bridge and have
  no NVLink.
- Selected storage: `/dev/nvme0n1p2`, ext4 root on a Lexar NM1090 PRO. The
  controller currently negotiates PCIe Gen4 x4 despite Gen5 x4 capability.
  Verified relocation receipts preserve inactive model/archive contents and original
  paths through symlinks. Root has about 278 GiB available after download and
  relocations; `/mnt/llm` has about 20 GiB available.
- `/mnt/llm` is a Samsung 860 EVO SATA SSD and is not used for this checkpoint.
- The second 2 TB SK hynix NVMe is Gen4 x4 but its main partition is unmounted
  NTFS. A read-only mount required an unavailable local Polkit/password prompt;
  free capacity is therefore unknown and excluded. It was not modified.

## Isolated engine and exact runtime

Installed engine:
`/home/joe/engines/tandem.cpp/v0.5.2-8d077f9fac33-sm120`.
CUDA 13.4.92 generated native `sm_120a` cubins. NCCL is absent; this is a
multi-GPU performance limitation, not a layer-split correctness blocker.
The launcher SHA256 is
`5ec9e853daa32868cd6f6dbb5a32d6c784619ca221f816a81fb18818fc474eb0`;
`libggml-cuda.so` is
`5851adc20458a00825fdb9c5829e009375ae4f3f037809754f8d3fc46e352ef1`.
All copied llama/ggml libraries resolve through `$ORIGIN`, not the build tree.

`run_tandem.sh` retains the historical 8K smoke configuration for reproduction.
The worker candidate is `run_long_context.sh`: both GPUs, equal layer split,
fixed 24GiB total expert cache, context-scaled physical batches, logical batch512,
FP16 K/V, Flash Attention, one sequence, `--fit off`, `--spec-type none`, and
`LLAMA_MOE_TAIL_SKIP=0`. It rejects context settings below 98,304 tokens.
The screen disables thinking for its scored arithmetic request; the staged
worker enables reasoning. Context and grounded tool checks are separate gates.

No `-lm none` is used: the expert backbone is larger than RAM. Store mode is
left to tandem.cpp's documented automatic gate, reserving OS memory and using
direct I/O for cold experts. The 110.60 GB Engram file remains an SSD-backed,
lazy mapped lookup table. MTP is not enabled because no verified compatible
DeepSeek-V4.1 MTP draft is published for this checkpoint.

The symmetric split preserves the full equal-VRAM cache budget. A 2:1 layer
split could favor GPU0's x8 link, but tandem.cpp also divides expert-cache
budget by the explicit tensor split; on two equal 32 GB cards that risks
wasting GPU1 capacity. It is therefore a measured follow-up candidate, not the
accuracy-first baseline.

## llama-swap and qualification

The two live experimental aliases are 128K Engineering and 256K Extended.
The earlier 8K alias was retired. Both use the existing GPU lease guard,
loopback backends, `/health`, a 900-second idle TTL and a 120-second graceful
unload timeout. Their definitions are in `llama-swap.long-context.fragment.yaml`.
`hermes.deepseek-worker.yaml` defines the dedicated `deepseek-tandem-worker`
profile with 80% compaction of Hermes's usable input budget after output
reservation.

The 128K operational profile has the pinned BF16 projector. A native still-image
request identified both halves of the test fixture, and Hermes completed a
verified single terminal read. The coding case passed after the prompt specified
integer expert IDs. The previous near-full text retrieval used the same backbone
without the projector. The 256K operational profile is configured for text.

The current live llama-swap configuration SHA256 is
`cfdfde4c01b211077a5a2d495f5fb35255328f734dc59a112ff56c099ea3f048`.
The previous configuration is backed up at
`~/.config/llama-swap/config.yaml.bak-tandem-20261130`.

The follow-up 256K A/B replay changed only the GPU expert-cache budget. Both
budgets returned the exact retrieval answer. The operating profiles use 24 GiB. See
[Cache qualification](CACHE-QUALIFICATION.md).

`smoke_test.py` records preliminary API/lifecycle behavior and hardware telemetry.
The 8K smoke is not worker qualification. The old keyword-based engineering
oracle has a documented false-negative limitation in
`evidence/smoke-assessment-correction.json`; no full accuracy PASS is inferred.
Omission/substitution counters are unavailable in this engine build; cache logs
and native-route source inspection do not prove per-token execution equality.

Rollback: stop only the owned experimental test unit, verify its GPU lease and
allocations are released, and leave production configuration untouched. The
historical additive-profile rollback script checks both current and backup
configuration hashes before restoring; do not run it against a subsequently
modified configuration. Staged worker profiles require no production rollback.

Long-context results and grounded Hermes admission are reported separately.
A context PASS establishes capacity and this retrieval/arithmetic workload only.
Matched coding accuracy, full agent tasks, exact expert counters, sustained
stability, three-tier RAM cache tuning, SATA/NVMe comparison, system energy and
ROI remain open. No automatic promotion or production acceptance is implied.
