# Persistent Tandem commissioning handoff

The broader continuation uses 128K only. See the
[model commissioning ledger](MODEL-COMMISSIONING-128K.md) for authorized
downloads, per-model evidence, and the remaining work. Existing 256K results
are historical evidence. No new 256K tests are scheduled.

## 2026-11-30 cache comparison and resumed deployment

- The matched 256K replay completed. Both arms processed the same 261,121
  uncached prompt tokens and returned total 1244 and delta 330. Keep 24 GiB
  for the 128K Engineering and 256K Extended profiles. See
  [Cache qualification](CACHE-QUALIFICATION.md).
- The pinned DeepSeek BF16 projector and source chat template were verified
  against the same model revision and stored alongside the existing model.
  Projector SHA256
  `0fdc4b7693f287e9665940cf42bd39c546ffe4f0def89c569d7d0e45d60d2df1`.
- At 128K, one Hermes terminal read and native still-image input passed. The
  original coding prompt left ID types implicit. The single coding-only retest
  with explicit types passed. Receipts are `evidence/engineering128-20261130.json`
  and `evidence/engineering128-coding-20261130.json`. The private nonce and
  tool trace remain in local state.
- llama-swap exposes 128K Engineering with the projector and 256K Extended
  for text. Use `hermes -p deepseek-tandem-worker` for the dedicated profile.
  It defaults to 128K and configures 80% compaction against the effective
  input budget. The earlier 8K and four obsolete archive aliases were retired.
  The live 128K route returned `OK`, appeared in `/running`, and then unloaded.
  See `evidence/llama-swap-128k-unload-20261130.json`. Both GPUs returned to
  idle usage of 36 and 20 MiB. The live configuration hash and backup path are
  in the [README](README.md).
- Three archived Qwen3.6 35B alternatives freed 79,916,797,952 available
  bytes on `/mnt/llm`. See `evidence/storage-relocation/archive-prune-20261130.json`.
  The GSQ-RCO Coder-MTP Q4_K_M Healed and Gyro-L Abliterated TQ3_0 champions
  remain with their shards, shared projector and draft dependency.
  A complete three-family reduction conflicts with active Hindsight and
  existing Hermes model defaults, which still depend on other local weights.
- The verified local specialist launch is documented in the existing fleet
  skill. Read-only independent review completed without using the Mini PC.
  [Fleet skill commit](https://github.com/Helminiak/agent-infrastructure/commit/77437eb6bec05781ff6b08534fbe72f81a663c32).
- The pinned engine lacks routed-versus-executed counters. Full accuracy,
  repeated-task reliability, storage-controlled speed and system energy
  qualification remain open.

## 2026-11-29 full-context ladder

Completed on2026-11-29. Reuse these results; do not repeat download, build,
relocation, hashes or completed context tests without a changed input or failure.

- Worktree `/home/joe/tandem-commissioning`, branch
  `engineering/tandem-5090fe-20261129`, based on PR32 commit48da5c8.
- Pinned release, original six-shard model, installed binary hashes and precision
  in `evidence/build-manifest.json` and `model-manifest.sha256`.
-256K/128K/64K actual near-full retrieval+arithmetic PASS. Summary and raw receipts
  in `evidence/context-final-halving-summary.json` and matching directory.
- Hermes256K admission + actual single terminal read PASS; sanitized receipt
  `evidence/hermes-context-probe.json`. Raw grounding traces private under
  `~/.local/state/tandem-5090fe/context-grounding/`.
- Context screen unit and Hermes unit both exited0, inactive. Own backend18161
  stopped; GPUs returned38/22MiB baseline. No competing test remains.
- Production config SHA256 at the end of the November 29 screen
  `62e091c9641fafc130ce34b45c5d8759060e7bb465bfd9b98b0adfef116416f8`
  unchanged by this screen. Primary llama-swap running; no models left loaded.
- Worker minimum98304. Staged256K/128K worker fragment validated, not installed
  live. Historical live8K profile is not worker-qualified. Never assign it as
  an engineering worker. Launch flags and context-sized workspaces are in
  `run_long_context.sh`; it enforces the minimum.
- No production promotion, driver/power change, model conversion/deletion,
  storage operation or service restart in the context-correction work.

## Next work

1. Reuse the existing coding/reasoning/Hermes task suite with real engineering
   tasks at128K/256K. Keep equal task inputs and checkpoints for engine comparisons.
   Do not interpret sparse filler retrieval as representative engineering accuracy.
2. Exact router-selected/executed equality remains unproven because pinned
   tandem lacks counters. Source policy and zero tail-skip are not an execution
   trace. Address instrumentation before full fidelity acceptance.
3. RAM expert cache is0. Three-tier residency tuning, warm/cold storage controls,
   SATA/NVMe matched copies, repeated task reliability and long sustained loads
   remain open. Keep other GPU workloads serialized through the existing guard.
4. Decode samples are11–14tokens, unsuitable as throughput qualification.
   GPU-only energy is measured; CPU/system and wallpower unavailable. Do not
   claim engineering tasks/kWh or cost advantage without actual task results.
5. Monitor upstream commit/release changes; rebuild only changed relevant code.
   No automatic promotion. Owner approval remains required for production.
6. Preserve Strata R01 work separately under `/home/joe/strata-commissioning`;
   the original Coder compatibility rejection is not rejection of Strata itself.

The November 29 screen used only owned transient units. To roll back the
November 30 registration, reverse the two DeepSeek entries and the dedicated
Hermes profile while preserving unrelated entries and the archive retirements.
The historical `rollback.sh` applies to its original configuration hashes.
