# Upstream artifact verification — 2026-12-07

Everything here was read from the HuggingFace API or the local filesystem during this session.
Nothing is inferred from a model card. Re-fetch command for each item is given so the result can
be reproduced independently.

## 1. The December 7 MTP weight update — VERIFIED

The GSQ-RCO repository republished every quantization on 2026-12-07 with a patched MTP layer.
The authoritative manifest is `mtp-patch/mtp-patch-20261207.json` in
`ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF` (repo revision `cd2fc3d89fd3b334b70a242f25893535e314a3a9`).

| field | value |
|---|---|
| source of MTP layer | `Qwen/Qwen4-35B-A3B` commit **`e45bb95`**, December 7 2026 |
| MTP layer | `blk.40`, Q4_K with BF16 indexer projections |
| patch file | `mtp-patch/mtp-patch-20261207.bin`, 486,792,192 bytes |
| patch sha256 | `05cb20f2a2d2b78535ddf8fdd2a3463feb179c9904f117d1584dd90516bfad7f` |
| reproducible build inputs | `mtp-patch/patch_mtp.py` (4,534 bytes) + the JSON itself |

### old → new mapping, and where our installed files sit

| file | size | old_sha256 | new_sha256 |
|---|---|---|---|
| IQ2_S | 13,386,391,840 | `69d0b85a261668d35177ec19c25cbbc813554febd217c8245ae47c21ed9f03e3` | `d7d93422aa6c6dc9b98aec2e641f4d623c01345e51a7252056694c794e09af11` |
| Q2_K_XL | 14,462,927,136 | `a9664f034322c58aa2f2ccc39e7dc98e4b794ffcb835493eff1580a82b45071d` | `a8b4b6a39d44fb17547b1fecf2882d59cd9b49de3c2c67ac666c2cbccfc28de8` |
| IQ3_XXS | 15,537,914,144 | `187f5736fdbb6e5a9446ac3b84f3f161a5c031fb29ebd0d413d62b7ed3d5457d` | `6c9edd5ee7913f23bb57160408b0f9c7acf9d92354b84dcaba7bdbc0a0e5b033` |
| IQ3_S | 16,613,949,728 | `8f6eca998b30c253110c9916abcdc6d3ce659e771036feed1d918c92e92beb6e` | `4177fa7433d4f4d98a079d2520ae85316151ed883b2a2f2fd1ab05d18c2d73c6` |

**Our installed IQ3_S is exactly `old_sha256` `8f6eca998b30c253110c9916abcdc6d3ce659e771036feed1d918c92e92beb6e`.**
So the drift reported earlier today is fully explained and is not corruption, not a bad download and
not a provenance defect: we hold the pre-MTP-update build, and upstream has moved to the patched
build. This is the authoritative answer to the open "engram/IQ3_S fingerprint" question — resolved by
the publisher's own manifest rather than by us overwriting any expected value.

Consequence for testing: the installed IQ3_S and a freshly downloaded IQ3_XXS would differ in **two**
variables (quantization *and* MTP layer). Any IQ3_S vs IQ3_XXS comparison must therefore use builds
from the same revision. New-build IQ3_S is being fetched for exactly this reason.

Reproduce:
```
curl -sL https://huggingface.co/api/resolve-cache/models/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/cd2fc3d89fd3b334b70a242f25893535e314a3a9/mtp-patch%2Fmtp-patch-20261207.json
```

## 2. MacBook Air candidates — sizes confirmed

From the same repository tree (`/api/models/.../tree/main?recursive=true`):

| candidate | file | bytes |
|---|---|---|
| 1 | IQ2_S | 13,386,391,840 (12.47 GiB) |
| 2 | Q2_K_XL | 14,462,927,136 (13.47 GiB) |
| 3 | IQ3_XXS | 15,537,914,144 (14.47 GiB) |
| — | mmproj BF16 | 902,822,048 (861 MiB) |
| n-gram, BF16 | `ngram/Qwen4-35B-A3B-ngram-BF16.gguf` | 40,960,917,696 (38.15 GiB) |
| n-gram, Q8_0 | `ngram/Qwen4-35B-A3B-ngram-Q8_0.gguf` | 21,760,487,616 (20.27 GiB) |

The BF16 n-gram table alone is 38.15 GiB, which cannot reside in a 16 GB unified-memory machine. The
Q8_0 table (20.27 GiB) also cannot. This is a hard constraint on candidate 1–3 feasibility *with the
n-gram table attached*. The table is only needed for the n-gram speculative path; a text-only,
MTP-disabled start does not require it, which is exactly the configuration the directive specifies
for the Mac.

## 3. LoRA leads — one of three verified

| lead | status as of 2026-12-07 | evidence |
|---|---|---|
| **Priority 2 — MATLOWAI KVLink Glue DPO v4** | **VERIFIED, available** | `MATLOWAI/kvlink-glue-dpo-qwen4-35b-a3b`, lastModified 2026-12-07T05:11:02Z, sha `6739be069af5` |
| Priority 1 — AntonDziuin GDN-SAPO v3 Cycle 15 | **NOT FOUND** | repo `AntonDziuin/Qwen4-35B-A3B-GDN-SAPO` returns invalid/not found; HF search for `gdn_lora_v3_cycle_15` returns no models |
| Priority 3 — Brisk Qwen4 coding adapter | **NOT FOUND** | repo `Brisk/Qwen4-35B-A3B-Coding` returns invalid/not found; HF search returns no models |

### MATLOWAI v4 — what it actually is (from its own README)

- 36.91 MiB f16 GGUF LoRA, `gguf/kvlink_glue_dpo_v4_nomoe.gguf`; PEFT equivalent
  `peft_v4_nomoe/adapter_model.safetensors` (62.24 MiB).
- 212 targets: attention + Gated DeltaNet (query-side). `r=8`, `alpha=16`, **`include_moe = false`**.
- Base model declared `Qwen/Qwen4-35B-A3B` — matches our base.
- `include_moe = false` means the adapter deliberately leaves the MoE expert tensors untouched and
  adapts only the attention/GDN reader. That is compatible with a MoE base; it is not evidence of a
  non-MoE base. Worth stating plainly because the filename `nomoe` invites the opposite reading.
- Recommended `dpo_scale = 0.35`, loadable as `--lora-scaled <file>:0.35`, claimed ~12 ms load.
- Publisher claims: −31% to −44% thinking tokens, `django` OOD 2/6 → 4/6, removes 65k cutoffs.
  **These are the publisher's numbers on their own harness and are not evidence of engineering
  accuracy on ours.** They must be re-measured against our frozen ledger with an adapter-disabled
  control and the same acceptance tests, per §13.

## 4. Foundation file drift (still open, low severity)

A's foundation `Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf` hashes to `513d029c…`, which matches
the project's recorded fingerprint but not the oid currently at that path on unsloth `main`
(`9ac1d6d2…`, identical byte size). Same shape as the IQ3_S case above and likely the same cause (a
republished build), but no publisher manifest has been found that documents it. Resolving it needs
the upstream revision we originally downloaded from. Not treated as a defect; recorded so it is not
silently forgotten.
