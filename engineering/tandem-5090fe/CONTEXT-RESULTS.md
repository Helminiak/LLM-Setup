# Long-context correction — 2026-11-29

Disposition: **CONDITIONAL ACCEPT for context capacity and this retrieval test**.
Full engineering-worker accuracy, fidelity instrumentation and economic
qualification remain open. No production promotion is requested.

The requested sequence completed: 262144 → 131072 → 65536. Worker context must
be at least 98304; 65536 is only the Hermes floor. A separate 98304 trial was
unnecessary because both larger contexts passed. Original model weights, FP16
KV, native routing policy and both GPUs were used. No engine rebuild was needed.

| Context | Actual prompt tokens | Retrieval + arithmetic | Request minutes | Prefill tokens/s | GPU-only Wh* |
|---:|---:|:---:|---:|---:|---:|
| 262,144 | 261,121 | PASS | 45.74 | 95.21 | 145.95 |
| 131,072 | 130,049 | PASS | 15.21 | 142.75 | 48.70 |
| 65,536 | 64,513 | PASS | 5.45 | 198.47 | 18.87 |

*GPU energy integrates sampled NVIDIA power across load and requests. It excludes
CPU and other system consumption; measured wall power is unavailable. These are
not costs per successful engineering task.

Each test used four engineering records spread through a near-full prompt,
requiring both retrieval and arithmetic: total1244 and delta330. All three
returned the exact expected JSON. Prompt-token usage was independently read
from the completed API responses; prompt-cache token counts were zero. Storage
and OS cache temperature were not reset or controlled, so these are not matched
cold-NVMe measurements. The 11–14 generated tokens are insufficient to establish
representative decode or reasoning throughput.

The fixed 24GiB total GPU expert cache leaves prefill workspace. Logical batch
is512; physical batch is128/256/512 as context halves. Both GPUs remain at their
existing575W limits. Highest sampled GPU temperature across the ladder was53C;
this workload does not establish power-limit or long-term stability qualification.
RAM expert cache is0; the full three-tier warm-RAM optimization is not qualified.

The first conservative small-batch attempts were stopped for projected runtime,
and a bounded-client attempt was replaced before completion. Their receipts
remain separate: incomplete tests are not model-capacity or correctness failures.
Earlier auto-cache64K/256K allocation failures are superseded for capacity by
these completed fixed-cache results; their original evidence remains intact.

Hermes subsequently passed at262144 context with one native terminal call, a
verified read of a private random nonce and the exact final contents. The probe
completed in261.36s and shut down its owned server; live config SHA was unchanged.
The tool prompt was short, so its result establishes admission and grounding,
not long-context multi-step engineering competence. Raw trace stays private; its
SHA256 and structured assertions are published.

## Acceptance traceability

| Requirement | Evidence | Disposition |
|---|---|---|
| Largest requested context, then halve | Final ladder summary and three result receipts | PASS |
| Minimum useful worker context96K | Worker launcher rejects lower values | PASS for staged profiles |
|64K only Hermes floor | No64K worker profile | PASS |
| Actual near-full retrieval and arithmetic | API usage, expected and actual JSON | PASS, one synthetic workload each |
| Original weights / no silent KV downgrade | Pinned model manifest, f16 flags, build manifest | PASS for configuration; no fresh full-model hash repeat |
| Dual-GPU operation | Engine logs and per-GPU telemetry | PASS for these requests |
| Exact selected/executed expert equality | Counters unavailable in pinned engine | NOT PROVEN |
| Hermes context admission + grounded terminal read | `evidence/hermes-context-probe.json`:256K,one terminal call,verified read,exact final nonce,exit0 | PASS |
| llama-swap worker configuration | Staged fragment validates; not applied live | STAGED |
| Production preservation | Final ladder configuration SHA unchanged | PASS |
| Full engineering accuracy, RAM tier, matched baseline and ROI | No matched full task campaign yet | OPEN |

## Reproduce only when needed

Use a fresh output directory; the runner refuses an existing summary. Serialize
GPU workloads through the existing lease guard. Do not unload a production model
for a test. Run persistent user services so session loss does not interrupt work:

```sh
systemd-run --user --unit=tandem-context-UNIQUE \
  --property=MemoryMax=48G --property=MemorySwapMax=2G \
  --property=RuntimeMaxSec=10800 --property=KillMode=control-group \
  /usr/bin/python3 /home/joe/tandem-commissioning/engineering/tandem-5090fe/context_ladder.py \
  --prefill-timeout 3600 --output-dir /home/joe/.local/state/tandem-5090fe/UNIQUE
```

Reuse completed receipts instead of rerunning this ladder.

Full final request receipts and prompts are published as deterministic lossless
`.gz` archives. Summary receipt hashes refer to the uncompressed bytes.
The summarizer accepts either plain JSON or these archives.
