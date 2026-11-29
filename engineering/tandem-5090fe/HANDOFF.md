# Persistent handoff — long-context correction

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
- Current production config SHA256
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

Rollback of this screen is only stopping its owned user unit. Staged profiles
require no production rollback. Historical `rollback.sh` requires exact current
and backup hashes and refuses unrelated config edits; it was not executed.
