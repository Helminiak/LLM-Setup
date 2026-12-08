# GSQ-RCO IQ3_S qualification — evidence packet for independent review

Prepared for Claude and Codex review. Every number below came from executed code on the
host, not from documentation or model claims.

## 1. Artifact under test

| item | value |
|---|---|
| Repo | `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF` (rev `59927ab1c064e8e822557d052bc92023ec7e26c3`) |
| Model file | `Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf`, 16,613,949,728 B |
| Model sha256 | `8f6eca998b30c253110c9916abcdc6d3ce659e771036feed1d918c92e92beb6e` — matches HF LFS oid |
| N-gram table | `ngram/Qwen4-35B-A3B-ngram-BF16.gguf`, 40,960,917,696 B |
| N-gram sha256 | `7acac59cc1bc60d702b85cb99bee81f9912a011b91e6051f836af5d45f70ad49` — matches HF LFS oid |
| mmproj | `mmproj-Qwen4-35B-A3B-BF16.gguf`, 902,822,048 B, sha256 `93d26db1c905ea7f…` — matches |
| Engine | llama.cpp `1.1.0-dev`, build `1`, commit `72a780e`, our `build-sm120` (Qwen4-capable) |
| Location | `/home/joe/models/gsq-iq3` (NVMe). `/mnt/llm` had only 46 GiB free vs 54.5 GiB needed |

N-gram table attachment **verified by memory map**, not by log line: `/proc/<pid>/maps`
shows 38.15 GiB of `ngram-BF16.gguf` mapped into the server process. RSS 1.09 GB, VmHWM
4.4 GB — i.e. lazy mmap as the vendor describes, not resident.

## 2. Configuration

Isolated candidate endpoint: GPU1, port 18999. GPU0 (18997) left as production throughout.

```
-ngl 999 --device CUDA0 --split-mode none          # all routed experts GPU-resident
--ctx-size {131072 | 262144} --cache-type-k f16 --cache-type-v f16 --flash-attn on
--reasoning-effort xhigh
--reasoning_budget_tokens: NOT sent (no artificial cap)
max_tokens per request: 16384
--parallel 1 --batch-size 2048 --ubatch-size 512 --load-mode mmap --lazy-mode on
```

## 3. A/B result — identical tasks, ctx, sampling, effort, completion budget

Same 17-case frozen suite (`suite_v2`, sha256 `9c77afb8…`), both sides `xhigh`, 16384
completion budget, no reasoning cap, identical prompt token totals (249,621 each).

| metric | candidate IQ3_S | production IQ4_XS |
|---|---|---|
| cases passed | **16/17 (94.1%)** | **17/17 (100%)** |
| total wall | 188.8 s | 204.8 s |
| prompt tokens | 249,621 | 249,621 |
| completion tokens | 26,694 | 28,986 |
| reasoning chars | 41,044 | 53,907 |
| truncated responses | 0 | 0 |
| prefill tok/s (median) | **1,218** | 733 |
| decode tok/s (median) | 184.7 | 192.8 |
| peak VRAM | **19,820 MiB** | 24,224 MiB |
| peak PSS | 5,819 MiB | 7,447 MiB |
| NVMe read during run | 0.0 MiB | 3,645.4 MiB |

### The single correctness difference, identified exactly

`h1_ledger_parse`, subtest 3. Input `A=-5\nB=5\nSUM=+\nCOUNT=*`.
Expected `{'': {'A': -5, 'B': 5, 'SUM': 0, 'COUNT': 2}}`.
Candidate returned `COUNT: 3` — it counts the derived `SUM` row as a numeric key when
computing `COUNT`. Production returns `2`. Reproduced on re-run; not a truncation
(`reasoning_chars` 10,577, `finish=stop`, `load_error` none).

## 4. MTP depth matrix — identical prompts, greedy, 512 completion tokens each

| config | decode median | wall total | draft acceptance |
|---|---|---|---|
| MTP off | 192.5 t/s | 9.85 s | n/a |
| **depth 2** | **221.2 t/s (+14.9%)** | **7.32 s** | **50–57%** |
| depth 3 | 183.2 t/s (−4.8%) | 8.85 s | 35–43% |

Depth 3 is **slower than no speculation at all**. Acceptance collapses from ~54% to ~38%,
so the third draft token's verification cost exceeds its yield. At 239K context, depth 2
acceptance held at 53.8% (14/26), mean accepted length 2.08 — consistent.

## 5. Context qualification

| ctx | loads | peak VRAM | long-context verified |
|---|---|---|---|
| 131,072 | yes | 19,674–19,820 MiB | 123,327-token needle 3/3; 123,310-token 5-needle 5/5 (both passes in A/B) |
| 262,144 | yes | 24,830–25,106 MiB | **239,471 tokens (91.4% of window), needle exact, truncated=0** |

239K request detail: prompt eval 38,759 ms / 239,457 tokens = **6,178 tok/s prefill**;
decode 124.1 t/s; total 38,977 ms; draft acceptance 53.8%.

### 262144 stability defect — genuine, reproduce-or-refute

The 262144 lane served the 239K request correctly, then **exited when the next request
triggered prompt-cache reallocation**:

```
W srv alloc: - making room for prompt cache entry, removing oldest entry (size = 2223.751 MiB)
W srv stop: cancel task, id_task = 1016
<process gone; GPU1 returned to 20 MiB>
```

No OOM line was emitted; the exit was silent. Working hypothesis: with 262144 + f16 KV +
MTP draft context, holding a second ~2.2 GiB cache entry exceeds VRAM headroom. Treat
262144 as **functional but not operationally stable across consecutive long requests**
until this is either fixed by cache settings or refuted with a counter-example.

## 6. What reviewers should check independently

1. Is `COUNT: 3` a real IQ3_S semantic error, or an artifact of our extraction path?
2. Is the MTP depth-3 regression plausible, or do the 512-token single-shot prompts
   under-represent depth-3 benefit on longer generations?
3. Does the silent 262144 exit indicate VRAM exhaustion, and what is the minimal
   configuration change that makes it stable?
4. Is 16/17 vs 17/17 within noise for one quantised build, given a single differing
   subtest — and what sample size would settle it?
5. Any confound in the A/B: different KV/VRAM footprint means the two ran at different
   memory pressure, and production showed 3,645 MiB of NVMe reads (its Engram faulting)
   that the candidate did not exhibit.

## 7. Verdict requested

Per the owner directive: do not replace the production model unless the candidate
demonstrates **superior or equivalent engineering accuracy and operational reliability**.
My reading is that it does **not** yet: accuracy is one subtest short, and 262144 is
unstable. State whether you agree, and what the shortest valid path to a verdict is.

---

# CORRECTION — §5 hypothesis was wrong; peer review and re-test overturned it

**My stated cause for the 262144 exit ("VRAM exhaustion from a second 2.2 GiB prompt-cache
entry") was wrong.** Claude identified the real cause from the kernel journal and I verified
it directly:

```
/sys/fs/cgroup/.../hermes-worker-proc_a296e82c150f.scope/memory.max = 4294967296  (4 GiB)
kernel: llama-server invoked oom-killer
kernel: Memory cgroup out of memory: Killed process 1725633 (llama-server)
        total-vm:160166972kB anon-rss:3901712kB file-rss:1121524kB
        oom-memcg=/user.slice/.../hermes-worker-proc_...
```

anon-rss 3.90 GB + file-rss 1.12 GB exceeded a **4 GiB memory cgroup**, because the server
was launched from inside a Hermes worker scope. This had nothing to do with VRAM (GPU1 had
~7.5 GB free) and nothing to do with 262144 as a context size.

## Consequence for production, not just the candidate

The production lane (18997) runs in the **same** 4 GiB cgroup class:

```
memory.max = 4294967296
memory.events: max 184791   sock_throttled 2393   oom_kill 0
```

184,791 memory-pressure events against a 4 GiB cap, ~6 GB swapped. Production has not been
OOM-killed yet, but it is running permanently pinned against the limit. **This is an
operational risk in its own right and is outside the candidate question.**

## Re-qualification of 262144 with a correct memory budget

Relaunched as a transient user unit with an explicit budget, outside the worker scope:

```
systemd-run --user --unit=gsq-iq3s-262144 -p MemoryMax=16G -p MemorySwapMax=16G \
  lane-gsq-iq3s.sh 262144 --spec-type draft-mtp --spec-draft-n-max 2
memory.max = 17179869184 (16 GiB)
```

Five consecutive long requests, the exact sequence that previously killed the process:

| req | prompt tokens | needle | finish | wall | cgroup mem |
|---|---|---|---|---|---|
| 1 | 199,577 | exact | stop | 0.4 s (cache hit) | 1.59 GiB |
| 2 | 209,534 | exact | stop | 33.7 s | 7.18 GiB |
| 3 | 219,519 | exact | stop | 36.0 s | 7.50 GiB |
| 4 | 229,503 | exact | stop | 38.2 s | 7.78 GiB |
| 5 | 239,463 | exact | stop | 40.1 s | 8.05 GiB |

```
oom_kill +0    memory.max hits +0    peak host mem 8.05 GiB / 16 GiB    lane survived (health 200)
```

**262144 is qualified**: it was never unstable, the launch method was. Peak host requirement
for sustained ~240K-token traffic is ~8 GiB, comfortably inside 16 GiB.

## What this changes in the verdict

The 262144 objection is **withdrawn**. What survives from both reviews:

1. **`COUNT: 3` correctness regression** — still real and still the blocking item. Neither
   reviewer could explain it away; Claude notes extraction is unlikely to turn 2 into 3 in
   code that loaded and ran, and Codex notes a repeatable engineering error alone fails the
   owner's replacement gate.
2. **The A/B is a single paired run** — 16/17 vs 17/17 is McNemar p = 1.0. It demonstrates
   neither inferiority nor equivalence. Both reviewers specify interleaved repeats of `h1`
   (≥20 per side) before any non-inferiority claim.
3. **Performance comparison is confounded** — production faulted 3,645 MiB of NVMe and was
   swapped against its 4 GiB cap; the candidate was not. The 1,218 vs 733 tok/s prefill
   advantage is not established and must be re-measured with matched memory budgets.
4. **The A/B candidate ran without MTP** — confirmed by both reviewers from the absence of
   draft-acceptance lines. The depth-2 configuration that would actually be deployed has no
   correctness-suite result.

**Verdict: do not replace production.** Both reviewers independently agree. The candidate's
one documented correctness regression must be resolved or shown to be extraction-only, and
the A/B must be repeated with matched memory budgets and MTP enabled on the candidate side.

---

# SECOND CORRECTION — Mac Air Codex review (independent machine, codex-cli 0.174.0, ChatGPT auth)

Reviewed on a separate host with a fresh sandbox. Four of its five objections are correct and are
accepted below; one is wrong and is refuted with the stored value.

## Accepted — my depth-3 claim was wrong as stated

I wrote "depth 3 is slower than no speculation at all". That is **not supported**:

```
off  wall_total = 9.85 s     d3 wall_total = 8.85 s   ->  d3 is 10.2% FASTER in total wall
prompt0  off 192.5  d3 184.8   (off faster)
prompt1  off 194.3  d3 183.2   (off faster)
prompt2  off 151.0  d3 183.2   (d3 faster)
```

Depth 3 lowers the **decode-rate median** by 4.82% but **improves total wall** and wins outright on
one of three prompts. The correct statement: depth 3 reduces median decode throughput versus
no-speculation but does not reduce end-to-end latency on this workload, and with three single runs it
cannot establish a general regression or its cause. Three runs, one per prompt, all ending
`finish=length` at 512 tokens, is thin evidence for any causal claim about verification cost.

## Accepted — aggregate totals silently treated missing fields as zero

```
ab-gsq / ab-prod, 17 rows each:
  prompt_tokens   present 15/17
  reasoning_chars present 12/17
  disk_read_delta present 13/17
```

My aggregate used `field or 0`, so absent fields became measured zeros. Both sides happen to show
exactly 249,621 prompt tokens because the same 15 rows carry the field, so the "identical prompt
tokens" observation survives — but the totals understate true values and must not be presented as
complete sums. Same applies to `reasoning_chars` and NVMe read totals.

## Accepted — long-prompt token counts were quoted from a different run

Recorded in the A/B files: **123,328** (`L1_123k_retrieval`) and **123,311** (`H1_123k_5needle`).
The packet quoted 123,327 / 123,310, which are the v2d-run values, not the A/B values. Mixed sources.

## Accepted — "finish=stop" for the failing case was not in the cited file

The `h1_ledger_parse` row in `run-ab-gsq.jsonl` has **no `finish` field** (keys: case, completion_tokens,
content_sha256, decode_tps, disk_read_delta_b, gpu_mib_peak, load_error, n, ok, passed, prefill_tps,
prompt_tokens, pss_kb_peak, reasoning_chars, shared_kb, swap_used_b, wall_s). `finish=stop` came from my
separate direct re-run, which is a different artifact. The 9/10 and the `COUNT: 3` value are in the file;
the absence of truncation is established by that separate run and should be cited as such.

## Accepted — "262144 is qualified" overstates the raw evidence

`ctx262144.log` alone shows the 239,457-token request and ends with cache eviction plus task
cancellation. The OOM kill, the cgroup limit, the 16 GiB relaunch and the five-request retest are
evidenced by kernel journal, `/sys/fs/cgroup` reads and a separate test run — not by that log. The
honest phrasing: 262144 serves long requests when given adequate host memory; the earlier failure was
a 4 GiB cgroup cap, proven from the kernel journal and separately re-tested, and the supporting
receipts live outside the log file.

## Refuted — the rounding objection is wrong

Reviewer: "`mtp-d3.json` gives `decode_median=183.25`; the underlying median is 183.246139,
conventionally 183.3".

`183.246139` to one decimal is **183.2**, not 183.3 — the second decimal is 4. The stored 183.25 is a
2-dp rounding of 183.246139, and 183.25 to one decimal is also 183.2. The packet's 183.2 is correct.
The −4.82% figure is reported correctly by both.

## Net effect on the verdict

Unchanged: **do not promote.** But the reasoning must rest on the right pillars, and the Mac Air
review sharpened them:

1. The `COUNT: 3` regression is recorded in the A/B file as `ok=false, passed=9, n=10`; the
   mechanism and reproducibility rest on a separate direct run and remain the blocking item.
2. One paired run is McNemar p = 1.0 — neither equivalence nor inferiority, whatever the repeat count,
   until a non-inferiority margin and power calculation are fixed in advance.
3. The A/B did not measure the deployable configuration (MTP depth 2 on the candidate side), which is
   the single most important missing measurement per this reviewer.
4. The depth-3 "regression" should not be used as a supporting argument at all.

## Accepted — "truncated responses: 0" was computed from 6 of 17 rows

Verified directly against both A/B files:

```
ab-gsq  : 17 rows | 'finish' present 6/17 | finish==length 0 | finish==stop 5
ab-prod : 17 rows | 'finish' present 6/17 | finish==length 0 | finish==stop 5
rows WITHOUT finish: c1-c8, h1_ledger_parse, h2_window_reduce, v1_digit
missing fields: prompt_tokens 2 (a1,a2) · reasoning_chars 5 · disk_read_delta_b 4
```

`finish_reason` is only recorded on the arith/engineering/toolcall paths, not on the code or vision
paths. The correct statement is therefore narrower and rests on different evidence:

> **None of the 6 rows that record `finish_reason` was truncated.** For the 11 rows that do not record
> it, non-truncation is established by `load_error = null` together with the test counts completing
> (`passed/n` fully populated, e.g. `h1` = 9/10) — a mid-token cut would surface as a SyntaxError, as
> it did in the pre-fix runs. It is *not* established by `finish_reason` for those rows.

This does not change the `h1` finding: a code block that parses and executes 10 subtests to a 9/10
result was demonstrably not truncated mid-line.

The same caveat applies to the other aggregate rows in this packet: `prompt_tokens` covers 15/17,
`reasoning_chars` 12/17, `disk_read_delta_b` 13/17, and all totals are sums over the rows that record
the field, not complete-suite sums.
