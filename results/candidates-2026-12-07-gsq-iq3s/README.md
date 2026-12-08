# GSQ-RCO IQ3_S — qualification record (2026-12-07)

Durable record of downloading, configuring, smoke-testing and A/B-benchmarking
`ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF` **IQ3_S** with the original **BF16 n-gram table**
on one RTX 5090, against the production Qwen4 IQ4_XS lane.

**Verdict: not promoted.** Production stands. The record below is complete enough to
reproduce every number and to re-open the decision without re-deriving anything.

---

## 1. Artifact under test

| item | value |
|---|---|
| Repo | `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF` |
| Revision | `59927ab1c064e8e822557d052bc92023ec7e26c3` |
| Model | `Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf` — 16,613,949,728 B |
| Model sha256 | `8f6eca998b30c253110c9916abcdc6d3ce659e771036feed1d918c92e92beb6e` |
| N-gram (BF16) | `ngram/Qwen4-35B-A3B-ngram-BF16.gguf` — 40,960,917,696 B |
| N-gram sha256 | `7acac59cc1bc60d702b85cb99bee81f9912a011b91e6051f836af5d45f70ad49` |
| mmproj | `mmproj-Qwen4-35B-A3B-BF16.gguf` — 902,822,048 B |
| mmproj sha256 | `93d26db1c905ea7fe0635cd85ff7622c477b94dc5d6fbe3f9926a14ad123d69a` |
| Engine | llama.cpp `1.1.0-dev`, build `1`, commit `72a780e`, local `build-sm120` |
| Install path | `/home/joe/models/gsq-iq3` (NVMe — `/mnt/llm` had 46 GiB free vs 54.5 GiB needed) |

All three sha256 values **equal the HF LFS oids**, so integrity is verified against the
publisher, not against a local re-hash alone.

The n-gram table is loaded via **`--ple`** (the same mechanism the production lane uses for
its Engram), not via a speculative-decoding flag. Attachment was verified from
`/proc/<pid>/maps`: **38.15 GiB of the BF16 table mapped**, RSS 1.09 GB, VmHWM 4.4 GB —
lazy mmap in host RAM, **zero VRAM**, as the vendor documents.

## 2. Settings

### Candidate (isolated: GPU1, port 18999)

```bash
CUDA_VISIBLE_DEVICES=1 \
llama-server \
  -m  /home/joe/models/gsq-iq3/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf \
  --ple /home/joe/models/gsq-iq3/ngram/Qwen4-35B-A3B-ngram-BF16.gguf \
  --mmproj /home/joe/models/gsq-iq3/mmproj-Qwen4-35B-A3B-BF16.gguf \
  --alias gsq-iq3s-candidate \
  --host 127.0.0.1 --port 18999 \
  -ngl 999 --device CUDA0 --split-mode none \
  --ctx-size 131072 --cache-type-k f16 --cache-type-v f16 --flash-attn on \
  --parallel 1 --batch-size 2048 --ubatch-size 512 \
  --load-mode mmap --lazy-mode on \
  --fit off --no-context-shift --jinja \
  --reasoning-effort xhigh --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 \
  --image-min-tokens 1024
```

Wrapper: `configs/lane-gsq-iq3s.sh {ctx} [extra args]`.
MTP: append `--spec-type draft-mtp --spec-draft-n-max 2` (or `3`).
Without those flags the MTP layer is **not** loaded — the six `unused tensor blk.40.nextn.*`
warnings in the log are the signal that MTP is off.

### Request parameters used for every comparison

| parameter | value |
|---|---|
| `reasoning_effort` | `xhigh` |
| `reasoning_budget_tokens` | **not sent** (no artificial cap) |
| `max_tokens` | `16384` |
| `temperature` / `top_p` / `top_k` | `0.0` / `1.0` / `1` (greedy) |
| `cache_prompt` | `false` |

### Launch method matters — 4 GiB cgroup OOM

Launching the server from inside a Hermes worker scope gives it
`memory.max = 4294967296` (**4 GiB**). A ~240 K-token request pushed RSS to ~4.9 GiB and the
kernel killed it:

```
Memory cgroup out of memory: Killed process (llama-server)
  anon-rss:3901712kB file-rss:1121524kB
  oom-memcg=.../hermes-worker-proc_....scope
```

**Correct launch** (outside the worker scope, explicit budget):

```bash
systemd-run --user --unit=gsq-iq3s-262144 \
  -p MemoryMax=16G -p MemorySwapMax=16G \
  --working-directory=/home/joe/models/gsq-iq3 \
  /home/joe/models/gsq-iq3/lane-gsq-iq3s.sh 262144 \
  --spec-type draft-mtp --spec-draft-n-max 2
```

**The production lane runs under the same 4 GiB cap** with 184,791 `memory.max` events and
~6 GB swapped. It has not been OOM-killed, but it is pinned against the limit. This is an
operational risk independent of the candidate decision.

## 3. A/B result — same tasks, ctx, sampling, effort, completion budget

Suite: `configs/suite_v2.json` (17 cases: 8 code, 2 code_hard, 1 engineering, 1 tool, 2
long-ctx, 2 arith, 1 vision). Both sides `xhigh`, 16,384 completion budget, no reasoning cap.

| metric | candidate IQ3_S | production IQ4_XS |
|---|---|---|
| cases passed | **16/17 (94.1%)** | **17/17 (100%)** |
| total wall | 188.8 s | 204.8 s |
| completion tokens | 26,694 | 28,986 |
| prefill tok/s (median, rows that report it) | **1,218** | 733 |
| decode tok/s (median) | 184.7 | 192.8 |
| peak VRAM | **19,820 MiB** | 24,224 MiB |
| peak PSS | 5,819 MiB | 7,447 MiB |
| NVMe read during run | 0.0 MiB | 3,645.4 MiB |

### Metric coverage — read this before quoting totals

`finish_reason` is recorded on only **6 of 17** rows per file (the arith/engineering/toolcall
paths). Missing: `c1–c8`, `h1_ledger_parse`, `h2_window_reduce`, `v1_digit`.
`prompt_tokens` missing 2/17 (`a1`, `a2`); `reasoning_chars` 5/17; `disk_read_delta_b` 4/17.

Therefore:
- "**truncated: 0**" means *none of the 6 rows that record `finish_reason` was truncated*.
  For the other 11, non-truncation is established by `load_error = null` plus fully populated
  test counts (`h1` = 9/10) — a mid-token cut surfaces as a SyntaxError, which is exactly what
  the pre-fix harness produced.
- Prompt-token, reasoning-char and NVMe-read totals are **sums over rows that record the
  field**, not complete-suite totals. Both sides total 249,621 prompt tokens because the same
  15 rows carry the field.

### The single correctness difference

`h1_ledger_parse`, subtest 3. Input `A=-5\nB=5\nSUM=+\nCOUNT=*`.
Expected `{'': {'A': -5, 'B': 5, 'SUM': 0, 'COUNT': 2}}`.
Candidate returned **`COUNT: 3`** — it counts the derived `SUM` row as a numeric key.
Production returns `2`. Recorded in `run-ab-gsq.jsonl` as `ok=false, passed=9, n=10,
load_error=null`. Mechanism and reproducibility were confirmed by a separate direct re-run
(not in that JSONL).

## 4. MTP depth matrix

Three fixed prompts, greedy, 512 completion tokens each (`results/mtp-*.json`).

| config | decode median | wall total | draft acceptance |
|---|---|---|---|
| MTP off | 192.5 t/s | 9.85 s | n/a |
| **depth 2** | **221.2 t/s (+14.91%)** | **7.32 s** | **50–57%** |
| depth 3 | 183.2 t/s (−4.82%) | 8.85 s | 35–43% |

**Depth 2 is supported and unambiguous**: every paired prompt improves, median decode
+14.91%, wall 9.85 → 7.32 s.

**Depth 3 must not be described as "slower than no speculation."** Its decode *median* falls
4.82%, but total wall is 10.2% **better** than off (8.85 vs 9.85 s) and it beats off on
prompt 2 by 21.35%. Three single runs, all ending `finish=length` at 512 tokens, cannot
establish a general regression nor attribute it to third-token verification cost.

At ~239 K context depth 2 acceptance held at 53.8% (14/26), mean accepted length 2.08.

## 5. Context qualification

| ctx | loads | peak VRAM | long context |
|---|---|---|---|
| 131,072 | yes | 19,674–19,820 MiB | 123,328-token 3/3 needles; 123,311-token 5-needle 5/5 |
| 262,144 | yes | 24,830–25,106 MiB | 239,471-token request (API usage; log records 239,457 evaluated), needle exact, `truncated=0`, prefill 6,178 tok/s |

**Consecutive long-request test at 262,144** (16 GiB cap), the sequence that previously died:

| req | prompt tokens | needle | finish | wall | cgroup mem |
|---|---|---|---|---|---|
| 1 | 199,577 | exact | stop | 0.4 s (cache hit) | 1.59 GiB |
| 2 | 209,534 | exact | stop | 33.7 s | 7.18 GiB |
| 3 | 219,519 | exact | stop | 36.0 s | 7.50 GiB |
| 4 | 229,503 | exact | stop | 38.2 s | 7.78 GiB |
| 5 | 239,463 | exact | stop | 40.1 s | 8.05 GiB |

`oom_kill +0`, `memory.max hits +0`, peak host memory 8.05 GiB of 16 GiB. **262,144 is
functional**; the earlier failure was the launch method, not the model or the context size.
Sustained ~240 K-token traffic needs ~8 GiB of host RAM.

## 6. Reproduce

```bash
# 1. fetch and verify
scripts/download.sh                     # resumable; verifies sha256 against HF LFS oids

# 2. launch (choose ctx and MTP)
systemd-run --user --unit=gsq-iq3s-262144 -p MemoryMax=16G -p MemorySwapMax=16G \
  --working-directory=/home/joe/models/gsq-iq3 \
  /home/joe/models/gsq-iq3/lane-gsq-iq3s.sh 262144 --spec-type draft-mtp --spec-draft-n-max 2

# 3. MTP depth matrix (off / d2 / d3), restarts between configs
scripts/run_mtp_matrix.sh

# 4. full A/B against production on GPU0:18997, identical settings
#    (runner lives with the qualification harness; see reports/QUALIFICATION_PACKET.md §2)
```

## 7. Independent review — three reviewers, all "do not promote"

| reviewer | host | verdict |
|---|---|---|
| Claude (Sonnet 5.5) | 5090FE | do not replace; proved the OOM cause from the kernel journal |
| Codex (local CLI) | 5090FE | do not replace; flagged the single-run weakness |
| Codex 0.174.0 | Mac Air, separate machine | do not promote; corrected four of my claims |

Full texts: `reports/claude-review.md`, `reports/codex-review.md`, `reports/macair-review.md`.

### Corrections the reviews forced (all accepted except one)

1. **Depth-3 claim withdrawn** — it is not slower end-to-end (see §4).
2. **Aggregates silently treated missing fields as zero** — corrected in §3.
3. **Long-prompt token counts** were quoted from the v2d run (123,327/123,310); A/B records
   123,328/123,311.
4. **"finish=stop" was not in the cited file** — `h1` has no `finish` field; that came from a
   separate re-run.
5. **"262144 is qualified" overstated the log** — the OOM/retest receipts live outside it.
6. **Refuted:** the Mac Air claim that the depth-3 median should be 183.3. `183.246139` to one
   decimal is **183.2**; the stored 183.25 also rounds to 183.2.

An earlier hypothesis of mine — that the 262144 crash was VRAM exhaustion from the prompt
cache — was **wrong** and is retained here only as a corrected record.

## 8. What is needed to re-open the decision

1. **The deployable configuration has never been accuracy-tested**: the A/B ran the candidate
   **without MTP**. Depth 2 is the config that would ship. This is the single most important
   missing measurement, named independently by all three reviewers.
2. `h1` ≥20 interleaved runs per side, with generated code and per-subtest outputs retained,
   to establish whether `COUNT: 3` is systematic.
3. A **non-inferiority margin and power calculation fixed before testing**, then ≥125 paired
   independent cases. Repeating the same 17 cases is not new evidence.
4. Re-measure performance with **matched memory budgets** — production's 3,645 MiB of NVMe
   reads and swap pressure confound the prefill comparison.
5. Fix the instrumentation: record `finish_reason` and `prompt_tokens` on **every** path.
6. Fix the **4 GiB cgroup cap on the production lane**, independently of this decision.

## 9. Provenance

- All numbers produced by executed code on 5090FE; none inferred from documentation.
- No production model was replaced, merged or deployed. No live-trading configuration touched.
- Issue record: [LLM-Setup #25](https://github.com/Helminiak/LLM-Setup/issues/25), referenced
  from [#36](https://github.com/Helminiak/LLM-Setup/issues/36).
- `SHA256SUMS` in this directory covers every file here.
