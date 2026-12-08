# Experiment registry — reconciled 2026-12-07 19:25 ET

One entry per candidate, with the evidence that decided its disposition. Nothing here is admitted
on a repository name or an author's claim: every "verified" line was read from an API, an artifact
header, or the runtime's own source today.

Baseline for every comparison: **BASE-GSQ-001** (manifest sha256
`7360c812b5ea278ba2da5af56508ae8e661f7cf68b745dfb43e8958c83aa863f`). No arm replaces it.

## Already-queued arms (from the 17:00 queue) — unchanged

| id | lane | variable | status |
|---|---|---|---|
| exp-02-effort-low/high/xhigh | GPU0 | reasoning effort (3 arms; "medium" is rejected by this template) | specs ready, request mode |
| exp-05-temp-0.3/0.6/0.8/1.0 | GPU0 | temperature | specs ready, request mode |
| exp-08-iq3xxs | GPU0 | foundation IQ3_XXS | spec ready, server mode |
| exp-08-q8engram | GPU0 | engram Q8_0 vs BF16 | **artifact now present** (see E-08) |
| exp-09-mtp-off/d1/d3 | GPU0 | MTP depth | specs ready |
| exp-16-ctx-65536/131072 | GPU0 | context tier | specs ready |
| exp-17-batch-1024-256 / 4096-1024 | GPU0 | prefill batch tier | specs ready |
| exp-03-kvlink-s1.0/0.35/0.15 | GPU1 | KVLink Glue DPO v4 scale | specs ready |
| exp-01-pi-fused-s0.5 | GPU1 | converted Pi/Hermes | superseded by exp-01-pi-v3 (below) |
| exp-10-reasoning-efficiency | GPU1 | reasoning tokens per accepted task | spec ready |

## New candidates

### EXP-20 — NInfer (neroued/Qwen4-35B-A3B-NInfer) — ADMITTED, pending runtime build

Verified: repo sha `1aecb886299a`, last modified 2026-12-07T15:43Z. Single artifact
`qwen4_35b_a3b.ninfer`, **34,205,684,228 B**, sha256
`7bc003cc38e087cd948caba1e297236577c14c076fbd853503aee3589530c072`, container v3, components
`[text, vision, mtp, dflash2]`, base `Qwen/Qwen4-35B-A3B` @ `e45bb9529f2e6c3f4c2c91984926a3e1619f296d`,
dflash2 companion `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7`.
Publisher supplies SHA256SUMS and a machine-readable manifest — provenance is better than most.

Runtime (Neroued/ninfer, Apache-2.0, C++): OpenAI- **and** Anthropic-compatible HTTP APIs, tools,
constrained output, vision, MTP/DFlash2, FP8 KV, shared-prefix caching. Build needs CUDA 13.4,
`sm_120a`, CMake 3.28+, C++20, Ninja, libjpeg, FFmpeg dev, hwloc≥2.5, liburing≥2.5, libcurl≥7.85.

Host check: `/usr/local/cuda-13.4` present, compute capability 12.0, so the stated toolchain
matches this machine. Admission needs ~34 GB disk (96 GB free) and a free GPU; the NF4 PLE
(10.73 GiB) is host-resident, which competes with the 29 GB currently available.

Why it is first in the new queue: it is the only candidate that changes the artefact *and* the
runtime while keeping an OpenAI-compatible surface, so the existing campaign runner and hidden
acceptance suite apply unchanged. Its published numbers (GPQA 87.12, AIME25 96.67, IFBench 45.67
strict, MMMU-Pro 76.3) are EvalScope benchmarks on the author's runtime and are **not** comparable
to our engineering KPIs; the arm must be judged on accepted tasks per hour and reasoning tokens per
accepted task, as usual. Benchmark order per directive: speculation off, then MTP, then DFlash2.

### EXP-21 — Strata (Niko1221/Strata) — DEFERRED, format compatibility unverified

The directive named "0.1.75.1". The release list shows **v0.2.28** (2026-12-05) as current, with
v0.2.27 and v0.2.26 before it — no 0.1.75.1 exists. Using the named version would have been a
guaranteed no-op, so this is recorded as a correction, not a variant.

Strata ships its own model packs (`strata-engine/Qwen4-35B-A3B-Strata`: Compact 11.49 GB,
Balanced 22.64 GB, Ultra 28.08 GB) and its README recommends ISTA-DASLab first — our publisher.
Whether its engine will load *our* GSQ-RCO IQ3_S GGUF is unverified; if it cannot, the comparison
stops being artifact-matched to BASE-GSQ-001 and becomes a different-weights comparison, which this
campaign does not run. First task at admission: feed it the existing IQ3_S file and see whether it
loads. Linux AppImage 295,553,528 B with SHA256SUMS published.
Community reports of quant-specific regressions and launcher issues are noted as
"test runtime parity before Loop features", per directive.

### EXP-22 — llama.cpp upstream (b13056, d7e1e79) — ADMITTED, isolated build only

Verified: tag `b13056` exists (release id 472939715); `d7e1e79` is a real commit by Aman Gupta,
2026-12-07T07:04Z. Isolated candidate binaries; the frozen production-intent executable at
`build-sm120` is not touched and not replaced. Comparisons must use identical model hashes and
identical argv; prefill/decode, SSD reads, memory pressure and end-to-end engineering performance
recorded per arm.

### EXP-23 — fused projection conversion — **COMPLETE**, and the premise partly dissolves

Built and verified today: `tools/lora/fuse_qkv_gate.py` + `verify_fused.py` +
`make_negative_control.py`, committed at `61cca0c`.

Layout is established by the runtime, not assumed: `src/models/qwen4exp.cpp:240` states "try the
merged **[a | b]** weight the converter writes", `:250` declares the merged tensor as
`{n_in, n_a + n_b}`, and `:281` passes ATTN_QKV (8192 rows) then ATTN_GATE (4096) for a
12288-row tensor. Conversion is exact: `A' = vstack`, `B' = blockdiag`, alpha kept at 64 with the
rank-doubling factor folded into B — because alpha is **file-global**
(`llama-adapter.cpp:221`) and doubling it would have rescaled the 380 carried-over tensors.
Verified end to end: 220/220 targets resolve, residual 0.000e+00 over 30 blocks, off-diagonal
exactly zero, 380 carried tensors byte-identical, and a deliberately row-swapped file is rejected
by four independent checks.

**New Pi-Agent v3.0 is already fused.** `jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA` @ `08c9142cf20b`
(last modified 2026-12-07T18:52Z) — `Qwen4-35B-A3B-Pi-Agent-v3-LoRA-F16.gguf`, 108,416,896 B,
sha256 prefix `a5f6a4c7c62042cf`. Inspected locally: 500 tensors, alpha 64, ranks {64: 60, 32: 190},
targets are `attn_qkv_gate` (fused), `attn_k/q/v/output`, `ffn_{up,gate,down}_shexp`,
`ssm_out`, `ssm_beta_alpha` — **250/250 targets resolve against BASE-GSQ-001, no conversion
needed.** So the earlier "adapter cannot be applied whole" conclusion applies to the older dymoo
file only, and the conversion path is retained for that class of file.

Caveat to carry into the arm: mixed ranks under one global alpha means effective scale 1.000 on the
rank-64 tensors and 2.000 on the rank-32 ones. A `--lora-scaled` sweep multiplies both.

### EXP-24 — EXL3 (Mia-AiLab) — DEFERRED, different runtime

Verified: 25 files, safetensors, `2.67 bpw`, 12.99 GiB GPU-resident (the 16 GB point of the series).
3.0 bpw (14.71 GiB) and 3.5 bpw (16.64 GiB) are **separate repos**, not variants of this one. Serves
through ExLlamaV3 / TensorFold, not llama.cpp: tool-calling, streaming and Hermes-native tool
support are unverified, and the campaign's runner and acceptance harness target an OpenAI-compatible
llama.cpp surface. Quality evidence is credible (KL 0.03877 vs BF16 over 128,266 tokens, top-1
94.26%). Disposition: revisit only if NInfer fails and a second non-llama.cpp engine is justified.

### EXP-25 — Pascal SM61 expert caching (MINI-PC GTX 1080 Ti) — DEFERRED

Different host, different service population (Hindsight lives there). Not attempted during a
qualification window; would start with a small context and an explicit memory admission test.

### EXP-26 — LoRA screening — ONGOING

Pi-Agent v3 screened and admitted (above). GDN-SAPO, Brisk, STEM and Hermes-adapted remain
unverified; admission criterion is the mechanical one already used: every target name resolves,
rank and alpha known, and the target set stated — including whether it touches routed experts
(both KVLink v4 and Pi v3 touch **zero** routed-expert tensors and only act on attention, shared
expert and SSM paths).

### EXP-27 — Looped Qwen4 (sliderforthewin) — DEFERRED

101 files, `ckpt_best.safetensors` style checkpoints plus published scorecards; no GGUF, so it
needs conversion before any llama.cpp comparison, and the directive forbids stacking unqualified
recurrence with speculation. The repo's own eval JSONL/scorecards are useful reference material
even while the model stays unadmitted.

### EXP-28 — Mubit sparse engram (NGram-Memory-512) — DEFERRED

52 files, 33 safetensors shards — a full model, not a drop-in engram table. Using it would replace
baseline artefacts rather than extend them, and the directive forbids modifying the frozen baseline
or replacing Hindsight. No action beyond this disposition.

## Duplicate reconciliation

- EXP-23 is the work already delivered under the 17:20 conversion task; no second card.
- EXP-26 overlaps the existing exp-14 provenance screen and the exp-07 scale sweep; both stay as
  they are and new adapters are screened *into* them rather than beside them.
- EXP-20/21/22/24 introduce genuinely new runtimes; they get new ids.
- EXP-01 is superseded by exp-01-pi-v3 (v3 needs no conversion). The dymoo conversion arm is kept
  as historical evidence, not as a queued experiment.

## Artifact ledger (this session)

| artifact | bytes | sha256 / evidence | state |
|---|---|---|---|
| `ngram/Qwen4-35B-A3B-ngram-Q8_0.gguf` | 21,760,487,616 | **hash MISMATCH** — first copy had the exact published size but sha256 `15eb832b…` vs publisher `537fac73…`; discarded, re-fetching | NOT verified |
| `loras/converted/qwen4-pi-hermes-concise-fused-qkvgate.gguf` | 100,302,304 | 220/220 targets, residual 0 | built, verified |
| `loras/incoming/v3.gguf` (Pi-Agent v3) | 108,416,896 | sha256 `a5f6a4c7c62042cf…` | downloaded, verified |
| `qwen4_35b_a3b.ninfer` (NInfer) | 34,205,684,228 | `7bc003cc38e087cd…` (published) | **not downloaded** |

## The engram download failed verification, and that changed the harness

The first Q8 engram copy had exactly the published byte count (21,760,487,616) and parsed as a valid
GGUF v3 with one tensor and `split.no=1` — and was still the wrong file: sha256
`15eb832bc5f24017…` against the publisher's `537fac733dd30320…`. Size and header were both
consistent with a good artifact, which is precisely why neither is evidence.

The method was calibrated on a known-good file rather than trusted: the BF16 engram hashes to
`7acac59cc1bc60d7…`, matching both the frozen manifest and the publisher's oid, so HF's `lfs.oid`
is the content hash and the comparison is sound.

Consequences, both committed:

- every arm spec declares the sha256 prefix of each artifact it uses, and preflight verifies them
  **before** any port, GPU or lane check. Tested both ways: a spec declaring the later IQ3_S
  re-release `4177fa74…` is refused with the hash named, while the frozen `8f6eca99…` passes.
- this caught a live provenance hazard: **HF main no longer serves our model.** The IQ3_S at `main`
  is now `4177fa7433d4f4d9…` (the Dec 7 re-release) while BASE-GSQ-001 froze `8f6eca99…` from
  revision `59927ab1`. Our local copy still verifies, so the baseline is intact — but a future
  re-download from main would have silently substituted a different model mid-campaign.
- exp-08-q8engram is blocked until the re-fetch verifies. It stays in the autodispatch first pair
  on GPU0, where the hash gate refuses the arm rather than running it on a bad engram.

Local artifact verification, all three matching expectations:

    IQ3_S    8f6eca998b30c253…   frozen manifest       (main now serves 4177fa74…)
    IQ3_XXS  6c9edd5ee7913f23…   current HF oid
    mmproj   93d26db1c905ea7f…   frozen manifest
    BF16 ple 7acac59cc1bc60d7…   frozen manifest

### Correction: the transfer was faithful; the delivery path is what fails

My first report said the download "was wrong". The accurate finding, after more measurement:

- two independent `curl` downloads of the same URL produced **different** hashes
  (`15eb832b…`, `79057ea1…`) with the **identical** size 21,760,487,616 and a valid GGUF header;
- range sampling of the second copy (header + 4-5 random 1 MB interior chunks) matched the CDN
  byte-for-byte at every point, and matched both `main` and the pinned commit `c126cf07`;
- the repository reports the same `lfs.oid` `537fac73…` and the same git blob `79eaad2db346…` for
  that file across `main`, `c126cf07` and an older revision — so the pointer is not version skew.

A static content-addressed object cannot hash differently on two downloads unless the
reconstruction is wrong. This repo is **Xet-backed** (`xetHash` present), and the evidence fits
Xet reconstruction producing size-correct, content-wrong output that varies per attempt.

Being tested: `hf_hub_download` with `HF_HUB_DISABLE_XET=1` against the pinned commit, which uses
the classic LFS CDN and verifies `537fac73…` before promoting the file.

Consequence for the campaign, independent of the outcome: **hash verification is mandatory for every
artifact, and `curl` is not an acceptable fetch path for Xet-backed files.** A size-and-header check
would have passed this file twice.

### Resolution: verified, and the fetch path is now pinned

`hf_hub_download(revision=c126cf07…)` with `HF_HUB_DISABLE_XET=1` produced the correct object:

    21,760,487,616 B   sha256 537fac733dd303202d4d13e517fd27eb0726b4e6452a45ae6540fa5db067ba0e
    GGUF v3, 1 tensor, split.count 2, split.no 1, split.tensors.count 912

So the diagnosis is settled: two `curl` fetches of a Xet-backed blob produced size-correct,
header-valid, content-wrong files (two different wrong hashes), while the classic LFS path produced
the published object first time. The transfer was never the problem; the reconstruction path was.

Two operational consequences, both applied:

- **Fetch rule:** large artifacts come from `hf_hub_download` with `HF_HUB_DISABLE_XET=1`, pinned to
  a commit, and are promoted only after the sha256 matches the advertised `lfs.oid`. `curl` is no
  longer used for these repos.
- **Storage:** the promoted file is a hardlink to the verified blob (link count 2), so it costs no
  extra space and survives cache eviction. `shutil.move` on an `hf_hub_download` result moves the
  *symlink*, not the bytes — that produced a dangling path for a moment and is worth remembering.

exp-08-q8engram is unblocked. Its artifact gate now passes on all three files (model `8f6eca99…`,
ple `537fac73…`, mmproj `93d26db1…`) and the arm proceeds to the next check, which is that the
port is still held by the frozen qualification lane.

Artifact ledger now reads: Q8 engram downloaded, **verified against the publisher hash**, 21.76 GB
hardlinked, bad copy removed.
