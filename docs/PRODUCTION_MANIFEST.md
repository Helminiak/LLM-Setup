# Production configuration manifest

Canonical record of what is deployed, what is proposed, and what has been rejected — per hardware
platform. Revision-controlled so that a release can be reconstructed exactly.

Status vocabulary (§15): RESEARCH · SCREENED · PRODUCTION CANDIDATE · QUALIFICATION IN PROGRESS ·
QUALIFIED · APPROVED FOR PRODUCTION · DEPLOYED · REJECTED · HOLD.

**A production candidate is not a production release.** Only the owner authorises promotion.

---

## 5090FE — GPU0 (reference / rollback configuration)

| field | value |
|---|---|
| status | **QUALIFICATION IN PROGRESS** (interval 2026-12-07 15:56→19:56 ET) |
| alias | `qwen4-iq4xs-q8engram-gpu0-qualification` |
| model | `Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf` — sha256 `513d029c8c267ee07c9d6742dd9958629bb73d4046604524ce3a6734b813120c` |
| engram | `Qwen4-35B-A3B-UD-Q8_K_XL-00002-of-00002.gguf` — sha256 `537fac733dd303202d4d13e517fd27eb0726b4e6452a45ae6540fa5db067ba0e` |
| mmproj | `mmproj-F16.gguf` — sha256 `3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6` |
| storage | NVMe `/home/joe/models/uds-a/` (SATA originals retained) |
| runtime | llama.cpp `b1-72a780e6a` (stock ggml-org tree, clean) |
| context / KV | 131072 / f16 / flash-attn on |
| sampling | temp 1.0, top_p 0.95, top_k 20, min_p 0.0 |
| reasoning | xhigh |
| speculation | none |
| VRAM observed | 24,094 MiB |
| restart | 13.0 / 17.6 / 16.3 s (NVMe); 58.1 / 55.5 / 56.1 s (SATA) |
| role | reference + rollback; do not promote past this without owner approval |

## 5090FE — GPU1 (challenger configuration)

| field | value |
|---|---|
| status | **QUALIFICATION IN PROGRESS** (same interval) |
| alias | `gsq-iq3s-candidate` |
| model | `Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf` — sha256 prefix `8f6eca99` |
| engram | `ngram/Qwen4-35B-A3B-ngram-BF16.gguf` |
| mmproj | `mmproj-Qwen4-35B-A3B-BF16.gguf` |
| runtime | llama.cpp `b1-72a780e6a` |
| context / KV | 262144 / f16 / flash-attn on |
| speculation | `draft-mtp`, n_max 2 |
| sampling | temp 1.0, top_p 0.95, top_k 20, min_p 0.0 |
| reasoning | xhigh |
| VRAM observed | 24,830 MiB |
| restart | 25 s (transient unit) |
| role | production candidate; not approved |

### Rejected and superseded GPU1 variants

| variant | disposition | reason |
|---|---|---|
| IQ3_S 2026-12-07 re-release (`4177fa74`) | **REJECTED** | build comparison mixed changes; wins `c4`, loses `a1`/`h1`. No demonstrated improvement. |
| IQ3_XXS (`6c9edd5e`) | **SCREENED — challenger retained** | no accuracy gain on real work; 1,026 MiB saving insufficient to justify a switch |
| KV cache q8_0 | **REJECTED** | −27 % throughput at 123K context |
| KVLink Glue DPO v4 LoRA | **REJECTED** | adapter loaded and took effect, but token effect unstable (438–4,097) |
| Mac 16 GiB as 35B host | **REJECTED** | engram table alone is 20–38 GiB |

## MacBook Air (M3, 16 GiB)

| field | value |
|---|---|
| status | **PRODUCTION CANDIDATE (Mac)** — ENG04 21/21 first pass |
| model | `Qwen3.8-9B-Distill.i1-MTP-Q6_K.gguf` (7.1 GiB) |
| runtime | llama.cpp `b13046` (Metal) |
| context | 16384, single slot |
| throughput | 12.7 t/s decode |
| resource | wired 8.7 GiB; swap 3.0/4.0 GiB under load; macOS responsive |
| scope | self-contained spec-driven tasks; agentic file-editing harness not yet provisioned |
| GSQ-RCO on Mac | **HOLD** — IQ2_S upstream artifact incomplete (declares 2 parts, only part 1 published) |

---

## Qualification evidence (this cycle)

- Engineering acceptance, 10 graded runs per model, hidden suites: **GPU0 10/10, GPU1 10/10**, 198
  assertions each, zero corrective attempts, zero escalation.
- Concurrent endurance, 1.07 h earlier run: 4,238 requests, 100 % success, swap growth 0.0 GiB.
- Current interval: 4 h required, frozen manifest `FROZEN_QUALIFICATION_MANIFEST.json`.

## Open gates

1. 4-hour concurrent interval must complete on the frozen configuration (in progress).
2. Independent review of the guard controls by Codex / Claude.
3. Engineering acceptance re-run at interval close.
4. Owner authorisation for any promotion.

Dispatch tick (`scripts/kanban_dispatch_tick.sh`): **not installed**, no timer enabled. When run it
serialises ticks with `flock` and re-checks the qualification lease immediately before dispatch; it
cannot stop a dispatch that is already in flight when a lease is created. See
`tools/qwenguard/README.md`.
