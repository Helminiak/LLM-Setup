# MacBook Air (16 GB M3) + GSQ-RCO — feasibility result, 2026-12-07

## Machine, measured

| | value |
|---|---|
| model | Mac15,12 (MacBook Air M3, 8 cores) |
| unified memory | 17,179,869,184 B = **16 GiB** |
| GPU | Apple M3, Metal 4, `MTL0: 12124 MiB` usable |
| disk free (start / end) | 27 GiB → 26 GiB |
| existing inference services | **`llama` (build b12765) serving `qwen38-mtp-q6` on :18080**, Ollama app on :11434 |
| incumbent model | `/Users/rosalandgroves/models/qwen38-9b-distill-mtp/Qwen3.8-9B-Distill.i1-MTP-Q6_K.gguf` — **9B**, Q6_K, ctx 64000 |
| swap at start | 4096 MB total, ~2.45 GB used |
| free RAM at start | 51–61% (~8–9.5 GiB), dropping to 16% under other load |

Correction worth recording: an early pass reported "no llama.cpp, no ollama on the Mac" because
`llama-server`, `llama-cli` and `ollama` were not on the non-login PATH. The Mac in fact has both a
working local llama.cpp server (as `~/.local/bin/llama serve`) **and** Ollama, plus a resident 9B
model. The "no incumbent" reading was wrong.

## What was tested

1. Installed llama.cpp **b13046** (`llama-b13046-bin-macos-arm64`, Metal, 17 MB prebuilt) under
   `~/llm-bench/`.
2. Downloaded **GSQ-RCO IQ2_S**, 13,386,391,840 B, sha256
   `d7d93422aa6c6dc9b98aec2e641f4d623c01345e51a7252056694c794e09af11` — **matches the published
   `new_sha256` exactly**.
3. Attempted load, text-only, single slot, MTP disabled, ctx 4096, `-ngl 24` (partial offload),
   once with b13046 and once with the incumbent's b12765, each bounded and self-cleaning.

## Result — two independent blockers

### Blocker 1: the published IQ2_S artifact does not load

Both builds reject it identically:

```
llama_model_load: error loading model: invalid split file name:
  /Users/rosalandgroves/llm-bench/models/Qwen4-35B-A3B-GSQ-RCO-IQ2_S.gguf
```

This is **not** a local download problem: the file hash equals the hash upstream publishes. It is
also **not** a stale `-of-00002` filename problem — the file was renamed to a plain name and the
error persisted, and direct inspection shows the GGUF contains **no** `split.no`, `split.count` or
`split.tensors.count` keys at all (`magic=GGUF v3`, `general.architecture=qwen4exp`). For contrast,
the same inspection of IQ3_S and IQ3_XXS also shows no split keys — and those load fine on the
5090FE. So the `-00001-of-00002` suffix across this repository is **cosmetic**, and IQ2_S is
separately malformed in a way the other quants are not.

Status: **upstream packaging defect in IQ2_S.** Not worked around, because working around a
malformed artifact would produce results that mean nothing.

### Blocker 2: the memory does not exist, independently of blocker 1

IQ2_S weights alone are **12.47 GiB**. The machine has ~8–9.5 GiB free with the incumbent 9B model
and Ollama resident, a 12.1 GiB Metal working set, and a 4 GiB swap file with 2.4 GB already in use.
A 12.47 GiB model cannot be resident; it would have to page continuously from SSD while the
incumbent and Ollama are evicted or thrashing. That is arithmetic, not an opinion, and it holds
whether or not the artifact were loadable.

The remaining candidates are larger still (Q2_K_XL 13.47 GiB, IQ3_XXS 14.47 GiB), so this is not a
"try the next quant" situation.

Additionally, the shared n-gram table cannot be used on this machine at all: BF16 is 38.15 GiB and
Q8_0 is 20.27 GiB, both larger than the entire SSD budget available. Text-only without n-gram is
the only conceivable mode, which is what was attempted.

## Conclusion — §12

**Do not deploy GSQ-RCO on the 16 GB MacBook Air.** Retain the incumbent
`qwen38-mtp-q6` (9B Q6_K, 64k ctx), which works and is already serving.

- No endurance run was attempted, because no configuration reached a state where one would be
  meaningful. Reporting an endurance number here would be fabrication.
- Codex priority on the Mac was never at risk: every load attempt was bounded, ran on an unused
  port (:18099), verified the responding server's identity before measuring, and cleaned up after
  itself. The invalid first attempt is called out above rather than quietly dropped — it had
  measured a *different* server on :18080 and its numbers were discarded.
- One genuine, reusable finding came out of it: on a 16 GiB Apple machine, a 35B-A3B class model at
  any of these quantizations is out of scope, and the `-of-00002` naming across this GGUF repository
  is cosmetic rather than structural.

If the owner wants a larger local model on the Mac, the constraint to break is memory (a 24/32 GB
machine), not quantization choice.
