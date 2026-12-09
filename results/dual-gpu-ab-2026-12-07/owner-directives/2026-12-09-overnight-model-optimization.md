# OWNER DIRECTIVE — OVERNIGHT MODEL OPTIMIZATION, POST-M12

Issued by the owner to the Hermes supervisor (`hermes-supervisor`) on 2026-12-09, 03:28 EST / 08:28 UTC.
Transcribed verbatim from the operator channel into this repository so the campaign has a durable,
hashable authority record. No wording was added, reordered or omitted.

---

Execute an autonomous seven-hour model optimization and engineering qualification campaign using both
RTX 5090s in parallel and all available secondary fleet resources.

## 1. Starting baseline

M12 is complete. Read the latest issue #36 receipt, TESTING_BOOK.md, PR #63 and subsequent changes before execution.

Standing configurations:

- GPU0: Basalt NVFP4, speculation depth 8, approximately 24,570 MiB VRAM.
- GPU1: GSQ-RCO IQ3_S with Pi-Agent v3, approximately 24,934 MiB VRAM.
- Both guards active and both lanes healthy at the last receipt.

Corrected-suite acceptance:

- Control: 11/24.
- Pi-Agent v3: 17/24.
- Fused Pi-Hermes s0.5: 16/24.
- Q8 Engram: 16/24.

Do not repeat the completed fused conversion, adapter equivalence, speculation-depth or relaxed-drafting
campaigns without a material upstream correction.

Preserve all existing evidence, rollback configurations and protected HOLD boundaries.

## 2. Immediate frontier reconciliation

Inspect today's Hugging Face and GitHub changes, including Qwen4 foundation revisions, GGUFs, adapters,
MTP heads, inference engines, recurrent implementations and the existing daily intelligence registry.

Prioritize actual changed artifacts over repository update timestamps.

The following upstream development is independently verified:

https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF

ISTA released an MTP patch for models predating December 7. The patch replaces 30 tensors in blk.40,
approximately 490 MB, with pre/post SHA-256 verification.

Determine whether our installed foundation already incorporates this update. If not, patch a separate
verified copy, preserving the original and rollback path. Never modify a shared Hugging Face cache blob.

## 3. GPU0 — Basalt engineering qualification

Keep the current Basalt configuration as the control.

- Compare high and xhigh reasoning where supported.
- Evaluate matched completion budgets.
- Test ENG06 and additional independently generated analytical engineering tasks.
- Investigate numerical correctness, native tool execution, multi-file repairs and long-context engineering.
- Screen the strongest genuinely new compatible engine or model candidate identified during frontier reconciliation.
- Consider Strata Balanced if its compatibility, storage requirements and runtime prerequisites are established.

Do not repeat speculation-depth 4/8/12 or relaxed-drafting comparisons already completed.

## 4. GPU1 — GSQ-RCO optimization

Execute in priority order:

1. Reconcile and qualify the updated MTP head against the existing head.
2. Measure fixed-length generation throughput, draft acceptance, latency and engineering acceptance.
3. Evaluate Pi-Agent v3 scales 0.5 and 0.75 against the existing scale-1.0 baseline.
4. Isolate whether the ENG06 failure is attributable to adapter strength, reasoning effort, completion
   budget or their interaction.
5. Close the outstanding Q8 Engram memory-measurement gap. Sample VmRSS, VmSwap, PSS, system MemAvailable,
   swap-in/out, storage I/O and memory pressure.
6. Evaluate task-specific routing between qualified configurations.

Do not assume the Q8 table improves analytical accuracy based on two accepted ENG06 attempts. Expand the
analytical workload using independent holdout tasks.

Use sequential single-variable comparisons before testing combined configurations.

## 5. Fleet collaboration

DeepSeek Flash 1017 coordinates the campaign and technical decision-making where available.

Codex independently evaluates benchmark methodology, experimental controls, engineering implementation and
acceptance evidence.

Claude actively collaborates on difficult reasoning, model architecture, adapter scaling, MTP and
inference-engine problems according to the escalation SOP.

Both agents must participate in actual improvement, not merely retrospective review.

MacBook Air: qualify previously researched Qwen 9B affine 4-bit and MiniCPM5 MLX candidates where resources
permit. Preserve Codex availability.

MINI-PC: maintain Hindsight continuity and investigate the documented retention-timeout CPU fallback problem
using isolated testing.

Subscription-only operation. No additional paid API consumption.

## 6. Productive engineering

Use real backlog assignments from our repositories wherever possible.

Continue engineering progress while testing. Every eligible worker should either execute productive
engineering, perform an active qualification experiment or independently review evidence.

All trading-related activity remains offline or simulation-only.

## 7. Seven-hour allocation

First 30 minutes: reconcile live configurations, upstream deltas, leases, resource capacity and rollback.

Next 90 minutes: execute parallel prioritized experiments.

Next 30 minutes: select candidate configurations, independently review evidence, complete prequalification
and freeze manifests.

Next four hours: concurrent frozen endurance qualification.

Final 30 minutes: post-qualification engineering acceptance, restoration or authorized integration,
documentation and morning report.

If screening overruns, do not shorten mandatory qualification or falsely declare acceptance.

Use persistent Kanban or durable execution mechanisms. Do not rely on an interactive gateway connection
remaining open. Reconcile receipts after disconnects before replaying work.

## 8. Final acceptance and deliverables

By the seven-hour checkpoint, provide:

- Updated model, adapter and inference-engine fingerprints.
- New upstream developments actually tested.
- Per-task correctness and acceptance, including failed and truncated attempts.
- Matched reasoning-token and completion-token measurements.
- Independently accepted engineering tasks per hour.
- Q8 versus BF16 Engram memory evidence.
- MTP draft acceptance and throughput improvements.
- Pi-Agent scale and reasoning-effort conclusions.
- Recommended primary and specialist worker configurations.
- Four-hour endurance evidence and post-qualification results.
- Exact remaining production blockers.

Update TESTING_BOOK.md and issue #36. Merge independently accepted improvements under the canonical SOP and
existing authority.

Do not create another indefinite research campaign. Select, quantify, qualify and propose a production
configuration. If promotion remains blocked, state the exact unmet requirement and retain the strongest
recoverable baseline.
