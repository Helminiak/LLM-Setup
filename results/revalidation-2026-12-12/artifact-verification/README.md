---
base_model:
- Qwen/Qwen4-35B-A3B
library_name: basalt
license: apache-2.0
pipeline_tag: image-text-to-text
tags:
- qwen4
- moe
- nvfp4
- basalt
- 1m-context
- multimodal
- one-copy
---

# Qwen4-35B-A3B — **NVFP4** single-file pack for the **Basalt** engine

The [Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B) open model (~35 B MoE, 3 B active)
quantized to **NVFP4** and packed into a single `.basalt v2` file for the
[Basalt](https://github.com/jesdga95/basalt) engine (Strata fork, sm_120). One file on disk,
one `config.json`, up.

> **Status: production pack, re-measured 2026-12-05 on two cards.** This release is the
> **one-copy** pack (34.4 GB, every tensor stored once) built from **RadixArk's calibrated
> NVFP4 checkpoint**; it bundles the MTP drafter **and** RadixArk's DFlash 2 block drafter.
> Decode **488 / 1,142 / 406 t/s** (conversation / structured / prose) on a 32 GB RTX 5090 and
> **392 / 923 / 337 t/s** on a 72 GB RTX PRO 5000 (1M ctx), needle 12/12 and probes 4/4 on both.
> Prefill is the big mover: **21,334 t/s at 16k tokens on the 72 GB card, +64 % vs the previous
> pack + build**. See [Artifact](#artifact) and [Benchmark](#benchmark--2026-12-05).
>
> **Since then (2026-12-06):** engine 0.7.0+ reads the pack unchanged, and `--ple-io ram`
> adds **+20 % prefill** on the 72 GB card (decode rows flat within run-to-run spread) — see
> [Optimization](#optimization--status).

## Benchmark snapshot — both cards (2026-12-05)

The same pack + engine on both cards of one box (24-core host, RTX 5090 power-limited to
410 W, RTX PRO 5000 at stock 300 W, no clock pins). Bench rows were measured in whole-card
windows with nothing else in flight; full conditions under
[Benchmark](#benchmark--2026-12-05).

| | RTX 5090 (32 GB) | RTX PRO 5000 (72 GB) |
|---|---|---|
| Context / slots | 512k · 24 | **1M** · 24 |
| VRAM budget | 30 GiB | 68 GiB |
| Decode — `basalt-bench` (conv / struct / prose) | **488 / 1,142 / 406 t/s** | **392 / 923 / 337 t/s** |
| Prefill 16k (`basalt-bench`) | **28,472 t/s** | **21,334 t/s** (**+64.5 %** vs the previous pack+build's 12,967) |
| Wall-clock suite (timed, zero-tolerance) | **5/5** · 0.149 s/pass (previous build 0.223) | **4/5** · 0.34–0.40 s/pass (see note 2) |
| Elastic KV ceiling | 1.99M cells | 5.40M cells |
| Needle / probes / preemptions | 12/12 EXACT · 4/4 · 0 | 12/12 EXACT · 4/4 · 0 |

**Two notes on reading these rows.** (1) A *single-stream gate probe* is not a stable
comparison on this box: it read **458.5** and **475.2 t/s** on the 32 GB card in two runs an
hour apart, and **378.1** vs **235.4 t/s** on the 72 GB card when the other card was serving
real traffic. Quote the `basalt-bench` rows above (whole-card windows, two repetitions within
2 % of each other), not that probe. (2) The 72 GB card's timed wall-clock suite passed **4 of
5**; the failing task is **`constraint-order`** (a puzzle whose only solution is `ACBD`, which
this model answers `BACD`, violating "B is not first") — a known Qwen4-35B-A3B weakness on
that probe, not an effect of this pack: it scores 0/3 to 1/3 depending on the run, because the
server samples at temperature 1.0. The same pack + build scores 5/5 on the 32 GB card. needle
12/12 and probes 4/4 hold on both cards.

Two independent bench repetitions agree within 2 % on every row on the 5090.

## Model profile

| Property | Value |
|---|---|
| Base | `Qwen/Qwen4-35B-A3B` (Apache-2.0) |
| Type | Causal LM + vision encoder (mmproj) |
| Parameters | 35 B total, **3 B active** (MoE) + 20 B n-gram embedding + 2 B MTP |
| Layers | 40 — `10 × (3 × (Gated DeltaNet → MoE) → 1 × (Qwen Sparse Attention → MoE))` |
| Hidden | 2048 · token embedding 248 320 (padded) |
| Attention | Hybrid: **Gated DeltaNet** (linear) + **Qwen Sparse Attention** (MQA indexer) |
| Experts | 256 total · **8 routed + 1 shared** · expert intermediate 512 |
| Gated DeltaNet | 32 V heads / 16 QK heads · head dim 128 |
| Qwen Sparse Attn | 16 Q / 2 KV heads · head dim 256 · RoPE 64 · indexer budget 512 blocks / 2048 tok |
| MTP | 1 layer (multi-token-prediction drafter), with its draft vocabulary |
| **Context** | **1 048 576 (1 M) native** — running live on a 72 GB card |
| Quant | **NVFP4** routed experts (calibrated scales) + int8 dense rows + FP8 hyper-connections |
| Shape key | `qwen4exp-40x256` (40 layers, 10 QSA + 30 GDN, 256 experts, n_kv 2, head_dim 256) |

The Qwen4 architecture pairs linear (Gated DeltaNet) and sparse attention with n-gram
embeddings for a small KV footprint and a native 1 M-token window.

## Artifact

| File | Format | Size | SHA-256 |
|---|---|---|---|
| **`Qwen4-35B-A3B-NVFP4.basalt`** | `.basalt` v2 — needs a Basalt build from **2026-12-05 or later** | 34 384 262 390 B (**32.02 GiB**) | `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` |
| `qwen4exp-40x256.prof` | cold-start expert profile (natural order) | 81 940 B | `8fdf6b5f9abef3617e4fc77afd8b074a2aeb451b497605a1fe9a769e584bb8c8` |
| `config.json` | Basalt serving config (v2) | — | see file |

Hash manifest: [`SHA256SUMS`](SHA256SUMS).

> ⚠️ **Engine requirement.** This pack carries the `dense_i8`, `head_i8` and `hc_fp8` sections
> that current Basalt kernels read (int8 dense rows, int8 output head, FP8 hyper-connections).
> **Older builds reject it at boot** with `hc_fused_read: the 2048-wide read needs the pack's
> hc_fp8 section` — update to `main` (2026-12-05 or later) rather than looking for an older file.

**What the pack contains.** 20 sections: NVFP4 routed experts (RadixArk's calibrated
codes + scales), `dense_i8` (attention, GDN, QSA and shared-expert projections as int8 rows —
their only copy), `head_i8` (int8 output head — its only copy), `hc_fp8` (hyper-connection
down/up matrices as E4M3 rows with one BF16 scale per row — their only copy), the small dense
tensors the decode path pools (routers, convolutions, norms), the n-gram table as **IQ4_NL**
(90 B/row), the Q8_0 token embedding, the **MTP** layer with its draft vocabulary, the
**DFlash 2** block drafter, the vision tower, the tokenizer and the model's chat protocol.
Every replaced copy leaves the file, which is why it is 34.4 GB (32 GiB) against the previous layout's 45.4 GB.
Experts land **100 % VRAM-resident** (~16.9 GiB) under `resident-experts`, so no expert-cache
pin is needed.

### Drafting — both drafters in the file

The pack carries the model's **MTP** layer **and** [RadixArk's DFlash 2 block
drafter](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2) (Apache-2.0, 754 MiB BF16
as released, stored rounded in the pack). On one card the engine's default is the block
drafter (7-token causal block in one pass, its selector picking through the target head's
top candidates); `--drafter mtp` returns to the MTP layer, and with several cards the MTP is
the default. Greedy output is identical with drafting on or off — the target verifies every
token. Measured on this pack: draft acceptance **~67 % (conversation), ~94 % (structured
output), ~60 % (prose)**.

## Provenance

| Role | Artifact | Source |
|---|---|---|
| **NVFP4 pack (this repo)** | `Qwen4-35B-A3B-NVFP4.basalt` | built 2026-12-05 |
| Source NVFP4 weights | `RadixArk/Qwen4-35B-A3B-NVFP4` (NVFP4 experts + FP8 PLE, **calibrated expert scales**) | RadixArk |
| DFlash 2 drafter | `RadixArk/Qwen4-35B-A3B-Dflash2` (BF16) | RadixArk |
| Base model | `Qwen/Qwen4-35B-A3B` | Qwen team |
| Engine | [jesdga95/basalt](https://github.com/jesdga95/basalt) (Strata fork, sm_120) | jesdga95 / Strata |

**Build (one-copy pack).** From RadixArk's NVFP4 checkpoint with the engine's converter, four
passes, each reading what the one before wrote:

```sh
python3 tools/convert/convert.py --checkpoint RadixArk-NVFP4 --ple-q iq4_nl --out BASE.basalt
python3 tools/convert/convert.py --checkpoint RadixArk-NVFP4 --dense-i8 only --splice BASE.basalt --out I8.basalt
python3 tools/convert/convert.py --checkpoint RadixArk-NVFP4 --splice I8.basalt \
    --head-i8 --hc-fp8 --drafter Qwen4-35B-A3B-Dflash2 --out HEAD.basalt
python3 tools/convert/convert.py --one-copy --splice HEAD.basalt --out Qwen4-35B-A3B-NVFP4.basalt
```

The converter **keeps RadixArk's calibrated expert codes and scales** rather than re-deriving
them with the generic Model-Optimizer rule, which scores **closer to BF16**: KLD mean
**0.0196** vs **0.0230**, top-1 95.69 % vs 95.19 %, PPL ratio 1.0009 vs 1.0015 (the engine
repo's `docs/precision/qwen4-35b-a3b.md` carries the full matrix). No re-training and no
weight modification beyond keeping the checkpoint's existing NVFP4 quantization, plus the
int8/FP8 re-expressions described above (each is the single stored copy of its tensor).

**vs the engine author's official pack** ([jesdga/Qwen4-35B-A3B-Basalt](https://huggingface.co/jesdga/Qwen4-35B-A3B-Basalt)):
that release converts from **Qwen's official BF16** checkpoint (KLD 0.0230 ± 0.0028, top-1
95.19 %, PPL 1.0015) and is also a one-copy layout with the same sections. This pack is the
higher-fidelity conversion (calibrated scales) and ships the DFlash 2 drafter inside the same
file; both need a current `main`.

## How to run in Basalt

> **Engine: Basalt `main` (builds from 2026-12-05 on).** The one-copy pack's `hc_fp8` /
> `dense_i8` / `head_i8` sections are what current kernels read; an older build refuses the
> pack at boot. (Builds from before 2026-12 also had a KV-cache corruption bug — use `main`.)

The model is a **`qwen4exp`** pack (the same arch Flash-Next runs). It is *not* tied to one
config — any Basalt build with the `qwen4exp` arch serves it. The
[`config.json`](config.json) in this repo is **one working example**; tune the caches/VRAM to
your box.

### Build the engine

```sh
git clone https://github.com/jesdga95/basalt && cd basalt
git checkout main
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBASALT_MODELS=qwen4exp   # or: all
cmake --build build -j            # -> bin/basalt, bin/basalt-bench
pip install -r requirements.txt
```

`-DBASALT_MODELS` is **required** — `qwen4exp` for this model (or `all`).

### Run

Two equivalent ways:

```sh
# A) single model, flags on the line
bin/basalt serve Qwen4-35B-A3B-NVFP4.basalt \
  --kv int8 --max-context 524288 --spec 8 \
  --resident-experts --vision --vram-reserve-mib 800 \
  --ple-io ram

# B) config file (v2) — this repo's config.json
bin/basalt serve --config config.json
```

Drop `qwen4exp-40x256.prof` beside the pack to load the cold-start expert ordering by name;
`--expert-profile-save <path>` refines it in place as traffic arrives. The server binds
`127.0.0.1` and speaks the **OpenAI + Anthropic** APIs.

`--ple-io ram` (needs a recent engine — verified on 0.7.0+) locks the pack's 11.23 GiB n-gram
(PLE) table in host RAM at start: measured prefill **+20 %** on a 72 GB card, confirmed over
two repetitions (decode rows flat within run-to-run spread). It needs ~12 GiB of free host
RAM; without the flag the table is read from SSD (correct, just slower on prompt-heavy traffic).

Use `--kv int8` for concurrency (only int8/fp16 have batch-attention kernels — k8v4/q4_0/nvfp4
KV make slots **serialize**). `--max-context 1048576` runs live on a 72 GB card with a ~68 GiB
VRAM budget; on 32 GB cards stay at 524288 (the KV pool is one 512k conversation plus room).

### Config (v2) — what each setting does

Basalt reads a v2 JSON config with three parts: an **`engine`** block (shared), a
**`models[]`** list (per-model), and a **`server`** block. The full file is
[`config.json`](config.json) — that's **how we run it**. The tables below explain each
setting so you can build your own; every value is a starting point, not a requirement.

**Engine** (shared across all models):

| Key | Example | What it does |
|---|---|---|
| `resident-experts` | `true` | Pin all 256 experts in VRAM (~16.9 GiB); no PCIe expert traffic. This is what makes decode fast. |
| `spec` | `8` | Speculative-decoding window (swept 8/16/32 on this build family — 8 wins; the policy picks ~2–4 tokens/window). `0` = off. |
| `prefill` | `auto` | Prefill strategy; `auto` lets the engine choose (prompt reads of ≥1k tokens run the experts as FP4 products). |
| `ple-io` | `ram` | IO mode of the n-gram (PLE) table — the pack's 11.23 GiB IQ4_NL section. `ram` locks the whole table in host RAM at start (hugepage-staged); `direct` (default) reads it from SSD with a ~90 MB row cache. Measured: prefill **+20 %** on a 72 GB card (confirmed over 2 reps; decode flat within spread). Needs ~12 GiB free host RAM; verified on engine 0.7.0+. |
| `relaxed-drafting` | `0.5` | How aggressively drafts are accepted (**lossy** — changes output under sampling; greedy/JSON/tools stay exact). |
| `prompt-cache` | `24` | Conversation checkpoints kept (host RAM, ~118 MB each). |
| `checkpoint-pool-mib` | `8192` | Page-locked RAM shared by slot checkpoints (LRU evicts past it). |
| `vram-reserve-mib` | `800` | VRAM headroom kept free of the model. |
| `conversation-cache-mib` | `65536` | Host conversation cache (parking tier for idle KV), MiB. |
| `conversation-cache-slots` | `32` | Max concurrent cached conversations. |
| `conversation-cache-min-free-mib` | `8192` | Stop parking when free RAM drops below this. |
| `conversation-cache-min-tokens` | `10000` | Only park conversations at least this long. |

**Model** (one entry per model in `models[]`):

| Key | Example | What it does |
|---|---|---|
| `model` | `Qwen4-35B-A3B-NVFP4.basalt` | Path to the pack. |
| `alias` | `qwen4-35b-a3b` | Name to use in the API `model` field. |
| `gpu` | `0` | Which GPU to run on. |
| `kv` | `int8` | KV-cache precision. **int8** (or fp16) for concurrency — only they have batch-attention kernels; `k8v4` is smaller but serializes slots. |
| `max-context` | `524288` | Context window (512k portable; **1 048 576 running live on 72 GB cards**). |
| `max-running` | `24` | Max concurrent requests. Measured: 24 slots ≈ 2× per-stream decode vs 16 on a 32 GB card, +75 % on a 72 GB card, preemptions 0. Watch `preemptions` in `/metrics` under real load — that is the revert signal. |
| `fit-max-tokens` | `true` | Clamp `max_tokens` to the remaining context instead of a 400. |
| `vision` | `dynamic` | Multimodal on (mmproj is in the pack; `dynamic` borrows expert-cache slots, no resident VRAM). On 32 GB cards, run it **off** for headroom. |
| `reasoning-budget-tokens` | `65536` | Thinking-token budget. |
| `reasoning-effort` | `high` | Reasoning effort level. |
| `thinking-loop-tokens` | `1024` | Per-loop thinking cap. |
| `temperature` / `top-p` / `top-k` | `1.0` / `0.95` / `20` | Sampling defaults (thinking mode). |

Recommended sampling (from the Qwen4 card): thinking `temp 1.0 / top_p 0.95 / top_k 20`;
non-thinking `temp 0.7 / top_p 0.80 / top_k 20 / presence_penalty 1.5`.

### Shape notes (from the engine)

The `qwen4exp` arch picks the shape from the pack's metadata. Qwen4-35B-A3B is the
**2048-wide** shape (16 attn heads, 32 GDN value heads, 128-wide indexer, 512 expert width,
256 hyper-connection rank, 256 experts / top-8). At this width the hyper-connection read runs
the engine's **fused FP8 chain** over the pack's `hc_fp8` rows, and decode reads the pack's
int8 dense rows and int8 head directly. Single GPU; all experts stay VRAM-resident.

## Optimization — status

- **One-copy layout.** Every tensor stored once (`dense_i8`, `head_i8`, `hc_fp8` replace their
  quantized copies) — 34.4 GB against 45.4 GB, with no behavioural difference.
- **Prefill — the big move: +64.5 %** on a 72 GB card (12,967 → 21,334 t/s at 16k tokens).
  Prompt reads of ≥1k tokens run the routed experts as FP4 products, which the engine
  measures at about twice the prompt-read speed with no measurable cost on the short
  conversation kinds (long-context prompt reads are where it costs a little KLD — see the
  engine repo's precision page).
- **PLE table in RAM — `--ple-io ram` (2026-12-06).** The n-gram table is the pack's 11.23 GiB
  IQ4_NL section; locking it in host RAM at start instead of SSD reads measured **prefill
  +20.4 %** on a 72 GB card (23,097 t/s, confirmed 23,065 over two reps). Structured/prose
  flat; conversation decode swings 387–435 t/s rep-to-rep (accept 64–69 %), so no decode
  gain is claimed. ~12 GiB of host RAM; verified on engine 0.7.0+.
- **Engine 0.7.0+ (2026-12-06).** Current `main` (0.7.0 + post-release batch) reads this pack
  unchanged — pack-form tolerance keeps the coupled `hc_fp8` read working. Structured decode
  +5.3 %; conversation draft acceptance shifted ~67 % → ~62 % with the redesigned drafter
  head, decode still net faster. The 2026-12-05 benchmark rows above predate both changes.
- **Decode.** Structured output and prose gain most (the int8 head's fused top-k and the
  batch-round fixes). Single-stream conversation decode is roughly flat: the probe that
  measures it swings ±4 % run to run, so we do not claim a gain there.
- **Concurrency.** 24 slots, every ready slot in every round, batch windows up to 256 rows,
  full-window drafting. Preemptions 0 on both cards.
- **Drafter — DFlash 2 in the file** (MTP also in the file, selectable). Draft acceptance
  ~67 % / ~94 % / ~60 % on conversation / structured / prose.
- **KV cache.** `int8` for concurrency; elastic KV spans VRAM + the host-RAM conversation
  cache (1.99M cells on a 32 GB card; 5.40M on a 72 GB card at a 68 GiB VRAM budget).
- **Expert profile.** Shipped `qwen4exp-40x256.prof` is cold-start; `--expert-profile-save`
  refines it on traffic.
- **Quality.** Timed wall-clock suite **5/5 on the 32 GB card** (0.149 s/pass, previously
  0.223) and **4/5 on the 72 GB card**, the one miss being `constraint-order` — a known
  weakness of this model (see note 2 above), which is stochastic under the server's temperature
  1.0 defaults. Needle 12/12 and probes 4/4 on every measured arm. Token bits no longer depend on the draft window's size, so a token read at
  spec 0 and in a verified draft window agree.

## Benchmark — 2026-12-05

**Conditions:** RTX 5090 @ **410 W** power limit and RTX PRO 5000 72 GB @ **stock 300 W**, no
clock pins · one-copy pack · `kv int8` · `spec 8` · `resident-experts` · `max-running 24` ·
512k ctx (32 GB card) / 1M ctx (72 GB card, 68 GiB VRAM budget) · no other requests in flight
(`/metrics` `running: 0` + `idle`) · whole-card windows, 2 repetitions · decode rows are
`basalt-bench`'s conversation / structured / prose sets, prefill is a 16k-token prompt. The
timed wall-clock and needle/probe rows were taken from live serving instances, which is why
the 72 GB card's wall row is reported as 4/5 with the failing task named.

| Metric | RTX 5090 (32 GB) | RTX PRO 5000 (72 GB) |
|---|---|---|
| tg conv | **488.0 t/s** (accept 66.8 %) | **391.6 t/s** (accept 67.0 %) |
| tg struct | **1,141.7 t/s** (accept 93.8 %) | **922.7 t/s** (accept 95.3 %) |
| tg prose | **406.1 t/s** (accept 60.2 %) | **336.5 t/s** (accept 62.3 %) |
| pp16384 | **28,471.5 t/s** | **21,333.6 t/s** |
| Wall-clock (timed, zero-tolerance) | **5/5** · 0.149 s/pass | **4/5** · 0.34–0.40 s/pass (`constraint-order`) |
| Needle / probes | **12/12 EXACT · 4/4** | **12/12 EXACT · 4/4** |
| VRAM (idle, weights + KV) | ~26.4 GiB / 32 (cap 30) | ~23.8 GiB / 72 (cap 68) |

**Against the previous pack + build on the 72 GB card** (same box, same flags, 2 reps):
prefill 12,967 → **21,334 t/s (+64.5 %)**, structured 865.9 → **922.7 (+6.6 %)**, prose
324.9 → **336.5 (+3.6 %)**, conversation 397.8 → 391.6 (−1.6 %, inside this card's run-to-run
band).

On the 32 GB card the previous build's recorded reads were a timed wall-clock suite of
**0.223 s/pass (5/5)** and a single-stream probe of 496–521 t/s; this pack + build reads
**0.149 s/pass (5/5)** and a probe of **458–475 t/s** across two runs. So the stable
comparison there is the wall suite (about a third less time per pass, same 5/5), while the
decode probe lands somewhere in its own ±4 % spread and is not evidence either way.

Single-stream conversation decode remains the hardest row (it is one request against a card
built for batching); the concurrency rows above are what the batch windows and slot array buy.

## Notes

- **Greedy output is bitwise identical** with either drafter on or off — the target verifies
  every drafted token. `relaxed-drafting` is the one deliberately lossy knob.
- **Int8 KV is the concurrency default**; only int8/fp16 have batch-attention kernels.
- **Vision** is inside the pack (`--vision`); `dynamic` borrows expert-cache slots for the
  duration of an image, so it holds no VRAM between images. Some builds start with vision off
  and need `--vision dynamic` explicitly.
- **1M context** needs a 72 GB-class card at a ~68 GiB budget; a 32 GB card's KV pool is one
  512k conversation plus room.
- The elastic KV ceiling is dynamic (VRAM free within the budget + the shrinkable expert-cache
  tail), so it reads a little differently under load than at rest.

## License & legal

The base model is Apache-2.0 ([Qwen/Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B));
this pack redistributes it quantized under the same license. RadixArk's checkpoint and
DFlash 2 drafter are redistributed under their own Apache-2.0 terms. Quantization and
packaging only — no re-training and no safety-relevant modification of the weights beyond
the numeric formats described above.
