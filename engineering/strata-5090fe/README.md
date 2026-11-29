# STRATA-5090FE commissioning — 2026-11-29

**Disposition: REJECT for the existing qualified Coder checkpoint.** Isolated published and development engines are installed and pass bounded startup tests. Neither candidate clears the exact-checkpoint compatibility gate. No production promotion, production configuration change, checkpoint conversion, alternate-model download or inference quality/performance claim is made.

## Identity and baseline reconciliation

The existing selectable `ready-gsq-coder` is `Qwen3.8-Flash-Next-GSQ-RCO-Coder-MTP_Q4_K_M-PER_STREAM-STEPS_3-HEALED`, two shards, **59,394,625,312 bytes (59.39 GB; 55.32 GiB)**. Its complete 1,256-tensor inventory contains **117,862,668,928 stored parameter elements**, including 51,200,245,760 in the disk-backed PLE embedding table. Excluding the embedded MTP block gives 116,514,464,640 elements. These are stored-element counts, not a claim about active parameters per token.

The approximate 120B identification is consistent with that inventory; approximately 120 GB is not this checkpoint's file size. The stale metadata `general.size_label=512x56B` also conflicts with the actual 256-expert tensor shapes. No checkpoint substitution was made. Existing upstream checkpoint pruning is part of its identity; this campaign performs no additional pruning or routing substitutions.

| Shard | Bytes | SHA256 |
| --- | ---: | --- |
| 00001 | 29,608,446,560 | `12f425436e2965b58f5e4232fe1e4bae79c0cd9f7ca9adf313ab8d2ebf8fe656` |
| 00002 | 29,786,178,752 | `cef21468d17a39f653914361eca9f8f7ec55ec2d8b02f364c808608c17b51e71` |

The inventory has 147 expert tensors (gate/up/down across 49 blocks), each declaring 256 experts. Native routed top-K is 10. The metadata context is 262,144, vocabulary 248,320, QSA indexer budget 2,048. The nominal Q4_K_M file is actually mixed precision; every tensor's type and shape is retained in `evidence/tensors.json`. Tokenizer tables and chat template are fingerprinted in `evidence/checkpoint-identity.json`.

Current selectable reference uses llama.cpp b11850, 262,144 context and q8_0 KV. This is an existing setting, not a newly approved precision downgrade. The older Git profile says port 1235, f16 KV and 250K context; port 1235 was unavailable during reconciliation. Actual llama-swap runs on 8080 and initially reported its models unloaded. The persisted qwen-worker default names q35-gpu0; no profile repair was applied to production. Historical desired settings are not proof of live configuration.

Prior qualified-with-limitations evidence is retained, not rerun or presented as a matched Strata result: the current catalog reports Coder blind21/21, hard-screen3/12, engineering/agent16/18 and critical0/18, approximately117tok/s. Zero critical failures in18 samples is weak evidence. Historical suites include quarantined oracle/spec ambiguities; preserve their exclusions. Reuse the frozen `results/p7-2026-11-11/suite_v1/{tasks.json,manifest.json,validate.py}`, and the existing inference-research engineering/Hermes suites. Detailed historical source references are in the upstream/evidence packet and the original repository results.

## Hardware and installation

Observed host: Ubuntu, i9-13900K, 65,932,832,768 bytes RAM, roughly 43.6GB available at inventory; two RTX5090 with 32,607MiB each; driver595.99.02. Build tools are CUDA13.4.92, GCC15.2.0 and CMake4.2.3. GPUs share a PCIe host bridge. Reported maximum link is Gen5x16 for each; idle readbacks show Gen1 and widths x8/x4. Loaded link generation/bandwidth has not been measured.

**The original checkpoint is on a Samsung 860 EVO SATA SSD at `/mnt/llm`, not NVMe.** That filesystem had 262.94GB available. The root Lexar NM1090 PRO NVMe had 383.87GB available at inventory. A second 2TB NVMe has partitions with no mountpoints; its usable free space was not established and is not counted. No models were moved or removed. Hashing the SATA-backed shards took75.85s and73.12s; these are checksum measurements, not inference bandwidth benchmarks.

Existing default/requested GPU limits are 575W per card and remain unchanged. The advertised 600W maximum is not treated as approval to exceed the existing envelope. Idle readbacks ranged approximately 33–44C. Sustained thermal stability, UPS limits, measured wall power and approved lower-power sweep boundaries remain unqualified.

| Candidate | Pinned provenance | Installation |
| --- | --- | --- |
| Published Qwen 0.1.69 | `a5bfe0369bfb9471fc72a7124910db93e40fd960`, CUDA13.0 | `/home/joe/engines/strata-5090fe/published-0.1.69-a5bfe0369bfb` |
| Development main | `8db8753d55850a1e36cf61db19faf8f08fa90f30`, CUDA13.4, sm120 | `/home/joe/engines/strata-5090fe/development-8db8753d5585` |

App v0.2.23 does not mean Qwen engine 0.1.71: that newer component is Inkling. The selected published archive is under release v0.2.22, SHA256 `85e2cb1f1624269eeb42c21b2693400ee898625bccb5be994ff101d3474f083f`; verified before extraction. The feed's archive size is 593,430,761 bytes. Binary digests, commands and dependency readbacks are in `evidence/build-manifest.json` and build events. Source CI CUDA builds passed; one Linux tooling settings-status test failed upstream, separately from serving/CPU/compile checks. Full branch/PR/issue/CI review is in `evidence/upstream-REPORT.md`.

`install.py` uses the documented direct CMake build, explicitly targets120 and bounds compilation to 4 jobs. It checks the pinned source HEAD and uses an exclusive installation lock. Prerequisites are existing CUDA/C++/CMake tools and a pristine checkout at the recorded SHA; no driver installation is performed. It stores isolated engine files and starts no model server. Reproduce with:

```bash
git clone https://github.com/Niko1221/Strata.git /home/joe/strata-source-review-20261129/source
git -C /home/joe/strata-source-review-20261129/source checkout --detach 8db8753d55850a1e36cf61db19faf8f08fa90f30
/usr/bin/python3 engineering/strata-5090fe/install.py
```

Do not clone over an existing directory; verify its HEAD and clean status before reuse. `inventory.py` uses the existing local llama.cpp GGUF reader plus system numpy/PyYAML. Its full hashing mode reads both original files without modifying them.

## Compatibility failure and bounded alternatives

1. **Observed first refusal:** upstream `gguf_geometry_test --real` exits1 on the actual shard: `qwen4exp.attention.compress_ratios[48] = 4`, inconsistent with the reader's interpretation of layer48 and full-attention interval4. Its synthetic upstream unit test passes. This refusal is an actual checkpoint test, not an inference failure fabricated from successful loading.
2. **Additional source-level blocker:** qwen4exp geometry does not subtract `nextn_predict_layers=1`; the original declares49 blocks while the compiled trunk expects48. Disabling MTP does not change that reader behavior.
3. **Observed strict conversion audit:** nine embedded block48 MTP projections/router tensors stored as Q5_K or Q8_0 are rejected because the importer requires BF16. There is one exact widening, zero lossy records in this checkpoint's audit, and no pack was written. Enabling `--compat-bf16` would change values/precision; it was not enabled.
4. Published and main geometry/conversion source files are byte-identical at the relevant commits. Open PR 6433 was inspected as the targeted MTP alternative: its helper requires a separate BF16/F32 draft block, rejects this combined/quantized checkpoint, and its downstream pipeline requantizes. It does not fix this embedded checkpoint or demonstrate the custom3-step normalization semantics. No build of that unsuitable PR was justified.

The upstream packer can also narrow F32 PLE convolution values to F16 under its default path. That is a general regression gate, **not an observed lossy conversion for this checkpoint**. Require complete inventory/equivalence and exact conversion records before any future load. The current QSA budget2048 matches the compiled value; it is not an additional defect for this checkpoint.

No trunk/draft tensors were dropped, metadata rewritten, model substituted or quantized to bypass these failures. Router-selected-versus-executed expert traces, logits/KLD, token agreement, thinking mode, Hermes tools, MTP and vision remain NOT_TESTED on Strata. Successful architecture-family and expert-format probes do not establish those properties.

## Acceptance and requirements traceability

| Requirement / phase | Status | Evidence / disposition |
| --- | --- | --- |
| P00 identity, configuration, prior results, resources | PARTIAL | Complete file/tensor identity and current config snapshot; loaded PCIe, sustained stability and historical power-envelope provenance unresolved |
| P01 upstream published/dev/PRs/fidelity defects | PASS for screening | Pinned manifest, source review, CI and targeted compatibility alternatives |
| P02 isolated install/build/startup | PARTIAL | Both binaries installed; startup/families/geometry/expert-format probes pass; development 64MiB CUDA arena tests pass on both GPUs; model API startup unavailable |
| P03 exact checkpoint / tokenizer / tools / MTP / vision /256K | FAIL | Actual metadata guard refuses; nine strict converter rejections. Tokenizer inventory only, no runtime compatibility claim |
| P04 llama-swap profiles/lifecycle/API/rollback | BLOCKED | Versioned `profiles.json` preserves reference and explicitly marks3 Strata candidates ineligible; no experimental backend falsely advertised as functional |
| P05 native three-tier hierarchy / fidelity knobs | BLOCKED | No engine tuning on an incompatible checkpoint; source-backed policies below |
| P06 matched8K/32K/64K/128K/256K cold/warm/sustained | NOT_TESTED | Identical checkpoint gate failed before inference; no throughput, correctness or token-agreement comparison |
| P07 accuracy-first adaptive/Pareto/power sweeps | NOT_TESTED | No eligible Strata configuration; no hardware power changes |
| P08 tasks/hour, tasks/kWh, electricity/cloud/SSD ROI | NOT_TESTED | No accepted task/energy/I/O samples; no economic advantage demonstrated |
| P09 larger model classes / DeepSeek | DEFERRED | Explicit prerequisite existing-Coder qualification failed; no oversized download or speculative compatibility claim |
| P10 reusable future qualification automation | PARTIAL | Pinned install, inventory, converter/geometry audit, smoke tests, version discovery, receipt comparison and 17 unit tests; actual benchmark/telemetry runner remains to be connected |
| P11 branch evidence / disposition / handoff / draftPR | See handoff | Sanitized evidence, reproducible scripts, limitations and rollback; publication readback recorded in final handoff |
| Preserve Hermes/HERDR/production / owner-only promotion | PASS for this screen | Existing config SHA before/after identical; no shared services stopped/reconfigured, drivers changed, model files removed or promotion performed |
| Complete native experts / no silent precision degradation | FAIL-CLOSED | No inference allowed after incompatible tensor/geometry gate; execution equality is NOT_TESTED, not a claimed PASS |

## Optimization policy and economics

Future eligible profiles must keep native expert selection independent of cache residency and retrieve/execute every miss. Source-backed controls include `STRATA_ROUTE_TAIL_SKIP=0`, `STRATA_ROUTE_TAIL_RENORM=0`, fp16 KV, no turbo/PLE ablation and blocking adaptive updates for the initial matched baseline. `STRATA_STAGE_PIN=0` is an investigated workaround for an upstream corruption report, not a qualified performance setting. Validate the exact binary's help/source before applying any flag. The versioned optimized profile is a blocked policy manifest, not a tested launch configuration.

Only after compatibility passes: reuse the existing GPU lease guard; serialize GPU work; compare symmetric/asymmetric layer splits and VRAM/RAM/NVMe budgets; verify miss execution and cache scheduling; then test prefetch/pinning/CPU execution/Flash Attention/prefix cache, MTP and KV alternatives with fidelity receipts. Do not use this plan as evidence those tests occurred. NVMe experiments require a verified unchanged copy on the mounted NVMe, not an assumption that `/mnt/llm` is NVMe.

ROI is **unavailable**, not zero-cost or favorable. No inference task completions, measured task energy, wall-power readings, SSD NAND-write counters, current electricity tariff or matched cloud billing were collected. GPU device selftests and build power are not engineering-task energy. The harness computes metrics only from explicit receipts: successes/total elapsed hours; successes/kWh; measured-energy cost/success; matched cloud cost avoided; rework/failure cost included in totals; SSD write amplification only with both host/NAND counters. GPU-only and estimated-system results must remain separately labeled. No model capacity class is justified for download by this screen.

## Regression harness, rollback and resume

```bash
/usr/bin/python3 -m unittest discover -s engineering/strata-5090fe -p test_harness.py -v
/usr/bin/python3 engineering/strata-5090fe/harness.py discover
/usr/bin/python3 engineering/strata-5090fe/harness.py compare reference.json candidate.json --output comparison.json
```

The comparison component rejects checkpoint substitution, incomplete tensor/expert evidence, unmatched prompts/samplers/seeds/context/cache/tasks, critical failures and missing lifecycle/rollback receipts. NOT_TESTED never counts as acceptance. The 17 unit tests validate gates and accounting; they are not model benchmarks. `smoke.py` performs bounded version/format probes and guarded CUDA arena checks; it does not start an API or prove model unload behavior. Raw private worker traces are excluded from GitHub.

Rollback for this screen is retention of the unchanged production stack: keep the installed engines inactive, do not apply `profiles.json` to production, and use the existing reference as before. The production llama-swap SHA remained `3e88f208ac6367d9cdf97efae0d162a8d5ab622ea7fe7b2f5e343b6cea0e2199`. A successful Strata model load/unload/API rollback has not occurred and remains gated. Preserve both original shards and isolated builds; no deletion is required.

Resume from `HANDOFF.md`. First acceptable next work is an upstream-supported lossless importer/geometry fix for this exact embedded MTP checkpoint, tested with the recorded hashes. Re-run only gates affected by a new pinned source revision. Do not spend a four-hour screening allocation on known-incompatible performance sweeps; this milestone ended early on reproducible correctness defects. Production promotion still requires owner approval.
