Reading additional input from stdin...
WARNING: This thread is configured to ask a human for approval. `codex exec` runs non-interactively and immediately rejects approval requests it receives.
- To review requests yourself, run this turn from the TUI.
- To change the thread's saved reviewer, pass `--config 'approvals_reviewer="auto_review"'` to `codex exec resume`.
- To disable approval prompts for this and future turns, pass `--config 'approval_policy="never"'` to `codex exec resume`.
OpenAI Codex v0.174.0
--------
workdir: /Users/rosalandgroves/gsq-review
model: gpt-6.1-sol
provider: openai
approval: on-request
sandbox: read-only
reasoning effort: medium
reasoning summaries: none
session id: 01a24f5c-601f-7450-be4a-a840f2d5b17d
--------
user
You are an independent reviewer on a separate machine. Read QUALIFICATION_PACKET.md in full, then the raw evidence here: mtp-off.json, mtp-d2.json, mtp-d3.json, run-ab-gsq.jsonl, run-ab-prod.jsonl, ctx262144.log. This is a qualification of ISTA-DASLab Qwen4-35B-A3B-GSQ-RCO IQ3_S with the BF16 n-gram table vs a production IQ4_XS lane on one RTX 5090. Do not modify anything. Answer: (1) any factual claim the raw evidence does not support; (2) any arithmetic or metric error; (3) whether the MTP depth-2 gain and depth-3 regression are supported as recorded; (4) whether the conclusion NOT to promote is justified; (5) the single most important missing measurement. Be adversarial, cite file and field. Under 700 words.
codex
I’ll read the packet and all six evidence files, then check the claims and calculations against the raw fields.
exec
/bin/zsh -lc "pwd && rg --files -g 'AGENTS.md' -g 'QUALIFICATION_PACKET.md' -g 'mtp-*.json' -g 'run-ab-*.jsonl' -g 'ctx262144.log'" in /Users/rosalandgroves/gsq-review
 succeeded in 0ms:
/Users/rosalandgroves/gsq-review
mtp-d2.json
mtp-off.json
run-ab-gsq.jsonl
mtp-d3.json
run-ab-prod.jsonl
QUALIFICATION_PACKET.md
ctx262144.log

exec
/bin/zsh -lc 'cat QUALIFICATION_PACKET.md mtp-off.json mtp-d2.json mtp-d3.json run-ab-gsq.jsonl run-ab-prod.jsonl ctx262144.log' in /Users/rosalandgroves/gsq-review
 succeeded in 0ms:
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
{
 "label": "off",
 "ts": 1796624344.5,
 "runs": [
  {
   "wall": 3.66,
   "prompt_tokens": 63,
   "completion_tokens": 512,
   "decode_tps": 192.5167133516557,
   "prefill_tps": 63.25929987016782,
   "finish": "length",
   "reasoning_chars": 1927,
   "draft_accept": null,
   "draft_total": null,
   "prompt_idx": 0
  },
  {
   "wall": 2.72,
   "prompt_tokens": 56,
   "completion_tokens": 512,
   "decode_tps": 194.30477864274877,
   "prefill_tps": 759.1058817150371,
   "finish": "length",
   "reasoning_chars": 2216,
   "draft_accept": null,
   "draft_total": null,
   "prompt_idx": 1
  },
  {
   "wall": 3.47,
   "prompt_tokens": 47,
   "completion_tokens": 512,
   "decode_tps": 151.00182768356993,
   "prefill_tps": 717.6887368678231,
   "finish": "length",
   "reasoning_chars": 2395,
   "draft_accept": null,
   "draft_total": null,
   "prompt_idx": 2
  }
 ],
 "decode_median": 192.52,
 "wall_total": 9.85,
 "ct_total": 1536
}{
 "label": "d2",
 "ts": 1796624357.0,
 "runs": [
  {
   "wall": 2.49,
   "prompt_tokens": 63,
   "completion_tokens": 512,
   "decode_tps": 237.27689703111346,
   "prefill_tps": 190.94380796508455,
   "finish": "length",
   "reasoning_chars": 2174,
   "draft_accept": 266,
   "draft_total": 489,
   "prompt_idx": 0
  },
  {
   "wall": 2.4,
   "prompt_tokens": 56,
   "completion_tokens": 512,
   "decode_tps": 221.22064443175518,
   "prefill_tps": 781.7298564967335,
   "finish": "length",
   "reasoning_chars": 2084,
   "draft_accept": 272,
   "draft_total": 476,
   "prompt_idx": 1
  },
  {
   "wall": 2.43,
   "prompt_tokens": 47,
   "completion_tokens": 512,
   "decode_tps": 218.75870914381434,
   "prefill_tps": 613.2327805539971,
   "finish": "length",
   "reasoning_chars": 2296,
   "draft_accept": 256,
   "draft_total": 510,
   "prompt_idx": 2
  }
 ],
 "decode_median": 221.22,
 "wall_total": 7.32,
 "ct_total": 1536
}{
 "label": "d3",
 "ts": 1796624371.0,
 "runs": [
  {
   "wall": 3.06,
   "prompt_tokens": 63,
   "completion_tokens": 512,
   "decode_tps": 184.83038105079868,
   "prefill_tps": 215.58582882485192,
   "finish": "length",
   "reasoning_chars": 1932,
   "draft_accept": 287,
   "draft_total": 668,
   "prompt_idx": 0
  },
  {
   "wall": 2.88,
   "prompt_tokens": 56,
   "completion_tokens": 512,
   "decode_tps": 183.1655450913426,
   "prefill_tps": 770.967564293188,
   "finish": "length",
   "reasoning_chars": 2177,
   "draft_accept": 263,
   "draft_total": 742,
   "prompt_idx": 1
  },
  {
   "wall": 2.91,
   "prompt_tokens": 47,
   "completion_tokens": 512,
   "decode_tps": 183.2461390110231,
   "prefill_tps": 514.493388212628,
   "finish": "length",
   "reasoning_chars": 2296,
   "draft_accept": 264,
   "draft_total": 739,
   "prompt_idx": 2
  }
 ],
 "decode_median": 183.25,
 "wall_total": 8.85,
 "ct_total": 1536
}{"case": "c1_frame_encode", "ok": true, "passed": 4, "n": 4, "load_error": null, "wall_s": 3.62, "prompt_tokens": 86, "completion_tokens": 649, "reasoning_chars": 1244, "prefill_tps": 612.4, "decode_tps": 189.4, "gpu_mib_peak": 19784, "pss_kb_peak": 5700912, "shared_kb": 108888, "disk_read_delta_b": 0, "swap_used_b": 24113233920, "content_sha256": "e16c35207f05fa2f807b3075fb2ab3d53974f010b6cc1c64fa162f8d6d5bc626"}
{"case": "c2_frame_split", "ok": true, "passed": 4, "n": 4, "load_error": null, "wall_s": 7.0, "prompt_tokens": 109, "completion_tokens": 1299, "reasoning_chars": 3861, "prefill_tps": 1218.1, "decode_tps": 189.2, "gpu_mib_peak": 19788, "pss_kb_peak": 5700911, "shared_kb": 109456, "disk_read_delta_b": 0, "swap_used_b": 24113233920, "content_sha256": "d0db1d29471b04dfb20d41936f0055752177e35b72515032466e50f5265ebac6"}
{"case": "c3_parse_ts_ns", "ok": true, "passed": 4, "n": 4, "load_error": null, "wall_s": 10.22, "prompt_tokens": 124, "completion_tokens": 1676, "reasoning_chars": 3806, "prefill_tps": 1283.7, "decode_tps": 166.9, "gpu_mib_peak": 19790, "pss_kb_peak": 5699439, "shared_kb": 109456, "disk_read_delta_b": 0, "swap_used_b": 24113172480, "content_sha256": "07f9dd89eef9412df451df1b9d07f4284544e12feeb952888515e96401832414"}
{"case": "c4_merge_intervals", "ok": true, "passed": 5, "n": 5, "load_error": null, "wall_s": 7.63, "prompt_tokens": 84, "completion_tokens": 1411, "reasoning_chars": 3710, "prefill_tps": 920.4, "decode_tps": 190.0, "gpu_mib_peak": 19790, "pss_kb_peak": 5698991, "shared_kb": 109456, "disk_read_delta_b": 0, "swap_used_b": 24113172480, "content_sha256": "ea3df04bd7d0f10a7b84560b1847a515cbe02536ace120baeef5de18e2d23501"}
{"case": "c5_quantize_budget", "ok": true, "passed": 5, "n": 5, "load_error": null, "wall_s": 2.71, "prompt_tokens": 100, "completion_tokens": 526, "reasoning_chars": 967, "prefill_tps": 1257.9, "decode_tps": 203.2, "gpu_mib_peak": 19790, "pss_kb_peak": 5698399, "shared_kb": 109456, "disk_read_delta_b": 0, "swap_used_b": 24113172480, "content_sha256": "49f488d61c72443db04e1f3f726328a41889cdd69cfcd78b10b89024c8c68f73"}
{"case": "c6_seq_gap", "ok": true, "passed": 4, "n": 4, "load_error": null, "wall_s": 1.44, "prompt_tokens": 87, "completion_tokens": 243, "reasoning_chars": 313, "prefill_tps": 1144.2, "decode_tps": 184.7, "gpu_mib_peak": 19790, "pss_kb_peak": 5698271, "shared_kb": 109456, "disk_read_delta_b": 0, "swap_used_b": 24113172480, "content_sha256": "c041e9f05cd6bd81e1aa9da9ef54977aa017e620ad036c0b054048f3d76d53cb"}
{"case": "c7_crc_hex", "ok": true, "passed": 3, "n": 3, "load_error": null, "wall_s": 2.07, "prompt_tokens": 70, "completion_tokens": 375, "reasoning_chars": 961, "prefill_tps": 827.6, "decode_tps": 193.0, "gpu_mib_peak": 19790, "pss_kb_peak": 5697823, "shared_kb": 109456, "disk_read_delta_b": 0, "swap_used_b": 24113172480, "content_sha256": "ca018ad85d478b81caf008e7dcf46f40ad86d1bd65825087c2999958455cc1f9"}
{"case": "c8_strip_trailing_cr", "ok": true, "passed": 5, "n": 5, "load_error": null, "wall_s": 2.48, "prompt_tokens": 82, "completion_tokens": 406, "reasoning_chars": 794, "prefill_tps": 950.4, "decode_tps": 174.0, "gpu_mib_peak": 19790, "pss_kb_peak": 5697135, "shared_kb": 109456, "disk_read_delta_b": 0, "swap_used_b": 24113172480, "content_sha256": "a324fc3537f7a1782aa3949900748fdf71ff4dce4300c780266f97a86aa9bb71"}
{"case": "h1_ledger_parse", "ok": false, "passed": 9, "n": 10, "load_error": null, "wall_s": 18.26, "prompt_tokens": 276, "completion_tokens": 3330, "reasoning_chars": 10577, "prefill_tps": 2199.6, "decode_tps": 184.3, "gpu_mib_peak": 19800, "pss_kb_peak": 5696479, "shared_kb": 109456, "disk_read_delta_b": 0, "swap_used_b": 24113156096, "content_sha256": "c309f718a6252de7fc94952c1ad7bb6f9ce106190eb03759412784c41035f504"}
{"case": "h2_window_reduce", "ok": true, "passed": 6, "n": 6, "load_error": null, "wall_s": 5.9, "prompt_tokens": 225, "completion_tokens": 1056, "reasoning_chars": 2266, "prefill_tps": 997.8, "decode_tps": 190.1, "gpu_mib_peak": 19800, "pss_kb_peak": 5958665, "shared_kb": 109448, "disk_read_delta_b": 0, "swap_used_b": 24140300288, "content_sha256": "818fcb91b592786975d097d25aee3dd98a882b49d3c1defdb9da09a6acb3400d"}
{"case": "e1_accept_timeout", "ok": true, "fix_line": "FIX: except (TimeoutError, socket.timeout):", "fix_ok": true, "why_ok": true, "wall_s": 48.88, "prompt_tokens": 428, "completion_tokens": 8952, "reasoning_tokens_est": 9155, "finish": "stop", "prefill_tps": 3393.0, "decode_tps": 184.1, "gpu_mib_peak": 19812, "disk_read_delta_b": 0, "content_sha256": "8da4e8290a98851595f4b858eb9dcf26f98c0edc99858c13407f1326281fdb12"}
{"case": "t1_toolcall", "ok": true, "detail": "read_file ['path']", "wall_s": 0.58, "prompt_tokens": 250, "completion_tokens": 44, "finish": "tool_calls"}
{"case": "L1_123k_retrieval", "ok": true, "needles_hit": 3, "of": 3, "wall_s": 16.68, "prompt_tokens": 123328, "completion_tokens": 54, "prefill_tps": 7629.9, "decode_tps": 150.5, "gpu_mib_peak": 19820, "disk_read_delta_b": 0, "swap_used_b": 24140300288, "finish": "stop"}
{"case": "H1_123k_5needle", "ok": true, "needles_hit": 5, "of": 5, "wall_s": 20.5, "prompt_tokens": 123311, "completion_tokens": 88, "prefill_tps": 7247.0, "decode_tps": 160.1, "gpu_mib_peak": 19820, "disk_read_delta_b": 0, "swap_used_b": 27722207232, "finish": "stop"}
{"case": "a1_exact", "ok": true, "answer": "142879", "expect": "142879", "wall_s": 35.41, "completion_tokens": 5715, "reasoning_chars": 10604, "finish": "stop"}
{"case": "a2_exact", "ok": true, "answer": "968678", "expect": "968678", "wall_s": 4.59, "completion_tokens": 834, "reasoning_chars": 1941, "finish": "stop"}
{"case": "v1_digit", "ok": true, "answer_got": "7", "wall_s": 0.86, "completion_tokens": 36, "prompt_tokens": 1061}
{"case": "c1_frame_encode", "ok": true, "passed": 4, "n": 4, "load_error": null, "wall_s": 7.48, "prompt_tokens": 86, "completion_tokens": 790, "reasoning_chars": 2065, "prefill_tps": 130.8, "decode_tps": 192.8, "gpu_mib_peak": 24224, "pss_kb_peak": 7625354, "shared_kb": 110248, "disk_read_delta_b": 35979264, "swap_used_b": 29629861888, "content_sha256": "d783488b24221a621fed29b67028bf331296de3473e72e8ecad2a5de8611ef09"}
{"case": "c2_frame_split", "ok": true, "passed": 4, "n": 4, "load_error": null, "wall_s": 14.87, "prompt_tokens": 109, "completion_tokens": 2813, "reasoning_chars": 9528, "prefill_tps": 732.7, "decode_tps": 192.4, "gpu_mib_peak": 24224, "pss_kb_peak": 7087420, "shared_kb": 110388, "disk_read_delta_b": 113610752, "swap_used_b": 29760897024, "content_sha256": "9ee96dbe2f90fc816eae56e742e81fd9ce011e62bde391daaba7732ed40ce911"}
{"case": "c3_parse_ts_ns", "ok": true, "passed": 4, "n": 4, "load_error": null, "wall_s": 15.2, "prompt_tokens": 124, "completion_tokens": 2816, "reasoning_chars": 7047, "prefill_tps": 752.1, "decode_tps": 188.7, "gpu_mib_peak": 24224, "pss_kb_peak": 7087432, "shared_kb": 110388, "disk_read_delta_b": 105967616, "swap_used_b": 29848657920, "content_sha256": "23f71ec02ca9b1b5db09c7d0ba9eb4f38839b0575cc1bac29fc8ab5a3b157f5d"}
{"case": "c4_merge_intervals", "ok": true, "passed": 5, "n": 5, "load_error": null, "wall_s": 7.55, "prompt_tokens": 84, "completion_tokens": 1412, "reasoning_chars": 3957, "prefill_tps": 551.1, "decode_tps": 193.3, "gpu_mib_peak": 24224, "pss_kb_peak": 6964916, "shared_kb": 110388, "disk_read_delta_b": 62992384, "swap_used_b": 29810196480, "content_sha256": "ea0e312d1671ebe854fc77d1e3cf9fce496f1526a19bfe0a43141857ef48688c"}
{"case": "c5_quantize_budget", "ok": true, "passed": 5, "n": 5, "load_error": null, "wall_s": 3.55, "prompt_tokens": 100, "completion_tokens": 637, "reasoning_chars": 1281, "prefill_tps": 639.4, "decode_tps": 195.9, "gpu_mib_peak": 24224, "pss_kb_peak": 6789926, "shared_kb": 110288, "disk_read_delta_b": 20508672, "swap_used_b": 29535813632, "content_sha256": "fc1b27fdda3ebb97d9b2f72fc12fe7e8281325c9d02bb5d1379438663f4f7f96"}
{"case": "c6_seq_gap", "ok": true, "passed": 4, "n": 4, "load_error": null, "wall_s": 2.9, "prompt_tokens": 87, "completion_tokens": 524, "reasoning_chars": 1212, "prefill_tps": 513.6, "decode_tps": 201.2, "gpu_mib_peak": 24224, "pss_kb_peak": 6789695, "shared_kb": 110288, "disk_read_delta_b": 12165120, "swap_used_b": 29765890048, "content_sha256": "30f25f6af7ee12be4e3845bd4c755639ca985943f77a25742d07c7c09082645b"}
{"case": "c7_crc_hex", "ok": true, "passed": 3, "n": 3, "load_error": null, "wall_s": 2.09, "prompt_tokens": 70, "completion_tokens": 354, "reasoning_chars": 546, "prefill_tps": 407.4, "decode_tps": 194.9, "gpu_mib_peak": 24224, "pss_kb_peak": 6789698, "shared_kb": 110288, "disk_read_delta_b": 14848000, "swap_used_b": 29790752768, "content_sha256": "87cadb9e96ace3ab292d83d0d3efd27497059ddf4d9fd08b63c2fea80b1262f5"}
{"case": "c8_strip_trailing_cr", "ok": true, "passed": 5, "n": 5, "load_error": null, "wall_s": 1.54, "prompt_tokens": 82, "completion_tokens": 245, "reasoning_chars": 523, "prefill_tps": 457.7, "decode_tps": 194.2, "gpu_mib_peak": 24224, "pss_kb_peak": 6789698, "shared_kb": 110288, "disk_read_delta_b": 10981376, "swap_used_b": 29786046464, "content_sha256": "5b6123108d075c333ae4036e8cfae94ac95dd4e53c121c8c96386401397c2373"}
{"case": "h1_ledger_parse", "ok": true, "passed": 10, "n": 10, "load_error": null, "wall_s": 22.6, "prompt_tokens": 276, "completion_tokens": 4269, "reasoning_chars": 13523, "prefill_tps": 1132.6, "decode_tps": 192.8, "gpu_mib_peak": 24224, "pss_kb_peak": 6789927, "shared_kb": 110288, "disk_read_delta_b": 158265344, "swap_used_b": 26720391168, "content_sha256": "829135ac623b5eb7ac0294b68194047be5993fdcb6f02e95dc11b49c209c3476"}
{"case": "h2_window_reduce", "ok": true, "passed": 6, "n": 6, "load_error": null, "wall_s": 6.32, "prompt_tokens": 225, "completion_tokens": 1143, "reasoning_chars": 2624, "prefill_tps": 990.0, "decode_tps": 195.1, "gpu_mib_peak": 24224, "pss_kb_peak": 6445559, "shared_kb": 110288, "disk_read_delta_b": 43864064, "swap_used_b": 27058806784, "content_sha256": "86633ed16f2ee94282ff28b18b81c24d5e7682965e2dc10cef79a48cd5c69a1b"}
{"case": "e1_accept_timeout", "ok": true, "fix_line": "FIX: except (TimeoutError, socket.timeout):", "fix_ok": true, "why_ok": true, "wall_s": 37.65, "prompt_tokens": 428, "completion_tokens": 7158, "reasoning_tokens_est": 7162, "finish": "stop", "prefill_tps": 1423.2, "decode_tps": 192.8, "gpu_mib_peak": 24224, "disk_read_delta_b": 213016576, "content_sha256": "a80cd26b6423e3a336ece9ef51894e830e6a7cd2dc18b6a844fed9cf4a87dd21"}
{"case": "t1_toolcall", "ok": true, "detail": "read_file ['path']", "wall_s": 0.64, "prompt_tokens": 250, "completion_tokens": 44, "finish": "tool_calls"}
{"case": "L1_123k_retrieval", "ok": true, "needles_hit": 3, "of": 3, "wall_s": 26.32, "prompt_tokens": 123328, "completion_tokens": 94, "prefill_tps": 4822.5, "decode_tps": 158.1, "gpu_mib_peak": 24224, "disk_read_delta_b": 2681495552, "swap_used_b": 27715821568, "finish": "stop"}
{"case": "H1_123k_5needle", "ok": true, "needles_hit": 5, "of": 5, "wall_s": 18.23, "prompt_tokens": 123311, "completion_tokens": 118, "prefill_tps": 8128.5, "decode_tps": 162.3, "gpu_mib_peak": 24224, "disk_read_delta_b": 348803072, "swap_used_b": 28038242304, "finish": "stop"}
{"case": "a1_exact", "ok": true, "answer": "142879", "expect": "142879", "wall_s": 32.04, "completion_tokens": 5620, "reasoning_chars": 9544, "finish": "stop"}
{"case": "a2_exact", "ok": true, "answer": "968678", "expect": "968678", "wall_s": 4.88, "completion_tokens": 907, "reasoning_chars": 2057, "finish": "stop"}
{"case": "v1_digit", "ok": true, "answer_got": "7", "wall_s": 0.96, "completion_tokens": 42, "prompt_tokens": 1061}
0.00.094.238 I srv  llama_server: initializing ...
0.00.094.246 I cmn  common_param: common_params_print_info: verbosity = 3 (adjust with the `-lv N` CLI arg)
0.00.095.345 W srv  server_setup: security: no API key is set and CORS allows all origins (see https://github.com/ggml-org/llama.cpp/pull/25655)
0.00.098.933 I srv    load_model: loading model '/home/joe/models/gsq-iq3/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf'
0.01.899.773 I cmn          init: llama threadpool init, n_threads = 8
0.01.965.527 I common_speculative_init_result: creating MTP draft context against the target model '/home/joe/models/gsq-iq3/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf'
0.02.667.246 I srv    load_model: loaded multimodal model, '/home/joe/models/gsq-iq3/mmproj-Qwen4-35B-A3B-BF16.gguf'
0.02.667.251 I srv    load_model: initializing, n_slots = 1, n_ctx_slot = 262144, kv_unified = 'false'
0.02.712.042 W srv          init: chat template supports preserving reasoning, it is enabled by default (may use more tokens, disable via --no-reasoning-preserve)
0.02.712.052 I srv  server_run_i: model loaded
0.02.712.111 I srv  server_on_li: listening on http://127.0.0.1:18999
3.27.441.658 I slot       select: id  0 | task -1 | selected slot by LRU, n_tokens = 0, t_last = -1
3.27.441.741 I slot launch_slot_: id  0 | task 512 | processing task, is_child = 0
3.30.712.949 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  24590, progress = 0.26, t =   3.24 s / 7591.09 tokens per second
3.30.986.418 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  26638, progress = 0.28, t =   3.51 s / 7585.41 tokens per second
3.31.264.357 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  28686, progress = 0.31, t =   3.79 s / 7570.79 tokens per second
3.31.545.897 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  30734, progress = 0.33, t =   4.07 s / 7552.04 tokens per second
3.31.828.740 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  32782, progress = 0.35, t =   4.35 s / 7531.74 tokens per second
3.32.097.116 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  34830, progress = 0.37, t =   4.62 s / 7534.99 tokens per second
3.32.367.020 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  36878, progress = 0.39, t =   4.89 s / 7538.36 tokens per second
3.32.637.826 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  38926, progress = 0.42, t =   5.16 s / 7540.27 tokens per second
3.32.910.455 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  40974, progress = 0.44, t =   5.43 s / 7539.40 tokens per second
3.33.183.599 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  43022, progress = 0.46, t =   5.71 s / 7538.12 tokens per second
3.33.458.626 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  45070, progress = 0.48, t =   5.98 s / 7534.29 tokens per second
3.33.737.422 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  47118, progress = 0.50, t =   6.26 s / 7526.87 tokens per second
3.34.017.150 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  49166, progress = 0.52, t =   6.54 s / 7518.40 tokens per second
3.34.297.252 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  51214, progress = 0.55, t =   6.82 s / 7510.24 tokens per second
3.34.578.616 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  53262, progress = 0.57, t =   7.10 s / 7501.82 tokens per second
3.34.860.481 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  55310, progress = 0.59, t =   7.38 s / 7492.46 tokens per second
3.35.143.415 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  57358, progress = 0.61, t =   7.66 s / 7483.86 tokens per second
3.35.427.365 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  59406, progress = 0.63, t =   7.95 s / 7474.07 tokens per second
3.35.712.626 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  61454, progress = 0.66, t =   8.23 s / 7464.53 tokens per second
3.35.998.952 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  63502, progress = 0.68, t =   8.52 s / 7454.21 tokens per second
3.36.286.817 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  65550, progress = 0.70, t =   8.81 s / 7443.59 tokens per second
3.36.574.737 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  67598, progress = 0.72, t =   9.09 s / 7432.61 tokens per second
3.36.863.837 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  69646, progress = 0.74, t =   9.38 s / 7422.61 tokens per second
3.37.154.382 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  71694, progress = 0.76, t =   9.67 s / 7411.83 tokens per second
3.37.447.464 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  73742, progress = 0.79, t =   9.97 s / 7399.77 tokens per second
3.37.742.565 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  75790, progress = 0.81, t =  10.26 s / 7387.11 tokens per second
3.38.038.193 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  77838, progress = 0.83, t =  10.56 s / 7374.15 tokens per second
3.38.334.732 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  79886, progress = 0.85, t =  10.85 s / 7361.67 tokens per second
3.38.633.482 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  81934, progress = 0.87, t =  11.15 s / 7348.64 tokens per second
3.38.933.493 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  83982, progress = 0.90, t =  11.45 s / 7335.26 tokens per second
3.39.234.432 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  86030, progress = 0.92, t =  11.75 s / 7321.90 tokens per second
3.39.537.144 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  88078, progress = 0.94, t =  12.05 s / 7308.25 tokens per second
3.39.842.049 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  90126, progress = 0.96, t =  12.36 s / 7293.79 tokens per second
3.40.146.772 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  92174, progress = 0.98, t =  12.66 s / 7279.98 tokens per second
3.40.325.350 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  93228, progress = 0.99, t =  12.86 s / 7247.80 tokens per second
3.40.431.266 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  93740, progress = 1.00, t =  12.97 s / 7229.25 tokens per second
3.40.670.061 I slot print_timing: id  0 | task 512 | prompt eval time =   13034.59 ms / 93744 tokens (    0.14 ms per token,  7191.94 tokens per second)
3.40.670.063 I slot print_timing: id  0 | task 512 |        eval time =     193.71 ms /    31 tokens (    6.46 ms per token,   154.87 tokens per second)
3.40.670.064 I slot print_timing: id  0 | task 512 |       total time =   13228.30 ms / 93775 tokens
3.40.670.064 I slot print_timing: id  0 | task 512 |    graphs reused =         12
3.40.670.064 I slot print_timing: id  0 | task 512 |   graph reallocs =          0    /     0        (same size) / (changed size)
3.40.670.066 I slot print_timing: id  0 | task 512 | draft acceptance = 0.69231 (   18 accepted /    26 generated), mean len =  2.38
3.40.670.781 I slot      release: id  0 | task 512 | stop processing: n_tokens = 93775, truncated = 0
3.46.669.500 I slot       select: id  0 | task -1 | selected slot by LCP similarity, f_sim_best = 0.500 (> 0.100 thold), f_keep = 0.386
3.47.408.530 I slot launch_slot_: id  0 | task 623 | processing task, is_child = 0
3.50.516.910 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  24576, progress = 0.34, t =   3.08 s / 7989.54 tokens per second
3.50.790.631 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  26624, progress = 0.37, t =   3.35 s / 7948.63 tokens per second
3.51.069.030 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  28672, progress = 0.40, t =   3.63 s / 7906.13 tokens per second
3.51.350.819 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  30720, progress = 0.42, t =   3.91 s / 7861.23 tokens per second
3.51.632.430 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  32768, progress = 0.45, t =   4.19 s / 7820.34 tokens per second
3.51.900.122 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  34816, progress = 0.48, t =   4.46 s / 7808.03 tokens per second
3.52.186.744 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  36864, progress = 0.51, t =   4.74 s / 7770.28 tokens per second
3.52.459.032 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  38912, progress = 0.54, t =   5.02 s / 7756.94 tokens per second
3.52.734.023 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  40960, progress = 0.57, t =   5.29 s / 7740.87 tokens per second
3.53.008.459 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  43008, progress = 0.59, t =   5.57 s / 7728.15 tokens per second
3.53.284.041 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  45056, progress = 0.62, t =   5.84 s / 7714.63 tokens per second
3.53.561.341 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  47104, progress = 0.65, t =   6.12 s / 7700.55 tokens per second
3.53.839.680 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  49152, progress = 0.68, t =   6.39 s / 7686.35 tokens per second
3.54.119.478 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  51200, progress = 0.71, t =   6.67 s / 7671.08 tokens per second
3.54.399.623 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  53248, progress = 0.74, t =   6.95 s / 7656.55 tokens per second
3.54.680.698 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  55296, progress = 0.76, t =   7.23 s / 7642.86 tokens per second
3.54.963.046 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  57344, progress = 0.79, t =   7.52 s / 7628.80 tokens per second
3.55.246.566 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  59392, progress = 0.82, t =   7.80 s / 7613.93 tokens per second
3.55.530.899 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  61440, progress = 0.85, t =   8.08 s / 7600.09 tokens per second
3.55.816.683 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  63488, progress = 0.88, t =   8.37 s / 7585.37 tokens per second
3.56.102.923 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  65536, progress = 0.91, t =   8.66 s / 7571.32 tokens per second
3.56.390.204 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  67584, progress = 0.93, t =   8.94 s / 7557.32 tokens per second
3.56.679.365 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  69632, progress = 0.96, t =   9.23 s / 7543.07 tokens per second
3.56.970.757 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  71680, progress = 0.99, t =   9.52 s / 7528.00 tokens per second
3.57.032.954 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  71828, progress = 0.99, t =   9.61 s / 7471.92 tokens per second
3.57.192.622 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  72340, progress = 1.00, t =   9.76 s / 7409.97 tokens per second
3.57.488.406 I slot print_timing: id  0 | task 623 | prompt eval time =    9867.14 ms / 72344 tokens (    0.14 ms per token,  7331.81 tokens per second)
3.57.488.408 I slot print_timing: id  0 | task 623 |        eval time =     212.41 ms /    49 tokens (    4.43 ms per token,   225.98 tokens per second)
3.57.488.409 I slot print_timing: id  0 | task 623 |       total time =   10079.55 ms / 72393 tokens
3.57.488.409 I slot print_timing: id  0 | task 623 |    graphs reused =         31
3.57.488.410 I slot print_timing: id  0 | task 623 |   graph reallocs =          0    /     0        (same size) / (changed size)
3.57.488.411 I slot print_timing: id  0 | task 623 | draft acceptance = 0.70000 (   28 accepted /    40 generated), mean len =  2.40
3.57.495.959 I slot      release: id  0 | task 623 | stop processing: n_tokens = 72406, truncated = 0
4.04.910.493 I slot       select: id  0 | task -1 | selected slot by LCP similarity, f_sim_best = 0.151 (> 0.100 thold), f_keep = 0.500
4.06.169.075 W srv          stop: cancel task, id_task = 728
4.06.974.573 W srv          stop: cancel task, id_task = 729
4.07.772.198 W srv          stop: cancel task, id_task = 731
4.08.582.783 W srv          stop: cancel task, id_task = 733
4.09.393.549 W srv          stop: cancel task, id_task = 735
4.10.207.773 W srv          stop: cancel task, id_task = 737
4.11.011.170 W srv          stop: cancel task, id_task = 739
4.11.819.062 W srv          stop: cancel task, id_task = 741
4.12.629.973 W srv          stop: cancel task, id_task = 743
4.13.435.507 W srv          stop: cancel task, id_task = 745
4.14.248.580 W srv          stop: cancel task, id_task = 747
4.15.048.765 W srv          stop: cancel task, id_task = 749
4.15.856.296 W srv          stop: cancel task, id_task = 751
4.16.671.317 W srv          stop: cancel task, id_task = 753
4.17.475.971 W srv          stop: cancel task, id_task = 755
4.18.299.218 W srv          stop: cancel task, id_task = 757
4.19.121.515 W srv          stop: cancel task, id_task = 759
4.19.930.254 W srv          stop: cancel task, id_task = 761
4.20.744.805 W srv          stop: cancel task, id_task = 763
4.21.558.090 W srv          stop: cancel task, id_task = 765
4.22.408.284 W srv          stop: cancel task, id_task = 767
4.23.180.332 I slot launch_slot_: id  0 | task 727 | processing task, is_child = 0
4.26.297.985 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  22528, progress = 0.09, t =   3.09 s / 7298.99 tokens per second
4.26.568.384 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  24576, progress = 0.10, t =   3.36 s / 7323.12 tokens per second
4.26.841.817 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  26624, progress = 0.11, t =   3.63 s / 7336.26 tokens per second
4.27.120.942 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  28672, progress = 0.12, t =   3.91 s / 7337.73 tokens per second
4.27.401.883 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  30720, progress = 0.13, t =   4.19 s / 7337.25 tokens per second
4.27.696.901 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  32768, progress = 0.14, t =   4.47 s / 7332.26 tokens per second
4.27.968.775 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  34816, progress = 0.15, t =   4.76 s / 7320.57 tokens per second
4.28.238.213 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  36864, progress = 0.15, t =   5.02 s / 7336.20 tokens per second
4.28.508.665 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  38912, progress = 0.16, t =   5.29 s / 7348.84 tokens per second
4.28.780.528 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  40960, progress = 0.17, t =   5.57 s / 7358.78 tokens per second
4.29.053.331 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  43008, progress = 0.18, t =   5.84 s / 7366.49 tokens per second
4.29.327.608 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  45056, progress = 0.19, t =   6.11 s / 7371.37 tokens per second
4.29.604.750 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  47104, progress = 0.20, t =   6.39 s / 7374.55 tokens per second
4.29.896.513 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  49152, progress = 0.21, t =   6.68 s / 7357.69 tokens per second
4.30.178.640 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  51200, progress = 0.21, t =   6.96 s / 7359.05 tokens per second
4.30.459.186 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  53248, progress = 0.22, t =   7.24 s / 7352.89 tokens per second
4.30.743.902 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  55296, progress = 0.23, t =   7.53 s / 7346.94 tokens per second
4.31.024.944 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  57344, progress = 0.24, t =   7.81 s / 7345.11 tokens per second
4.31.307.316 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  59392, progress = 0.25, t =   8.09 s / 7342.07 tokens per second
4.31.590.809 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  61440, progress = 0.26, t =   8.37 s / 7338.47 tokens per second
4.31.873.971 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  63488, progress = 0.27, t =   8.66 s / 7334.68 tokens per second
4.32.159.153 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  65536, progress = 0.27, t =   8.94 s / 7330.92 tokens per second
4.32.445.350 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  67584, progress = 0.28, t =   9.23 s / 7325.42 tokens per second
4.32.749.464 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  69632, progress = 0.29, t =   9.53 s / 7307.19 tokens per second
4.33.038.889 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  71680, progress = 0.30, t =   9.82 s / 7300.24 tokens per second
4.33.328.870 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  73728, progress = 0.31, t =  10.11 s / 7293.94 tokens per second
4.33.638.244 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  75776, progress = 0.32, t =  10.42 s / 7274.30 tokens per second
4.33.932.430 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  77824, progress = 0.33, t =  10.71 s / 7266.12 tokens per second
4.34.227.474 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  79872, progress = 0.33, t =  11.01 s / 7257.51 tokens per second
4.34.524.952 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  81920, progress = 0.34, t =  11.30 s / 7247.98 tokens per second
4.34.839.134 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  83968, progress = 0.35, t =  11.60 s / 7236.95 tokens per second
4.35.139.521 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  86016, progress = 0.36, t =  11.92 s / 7218.71 tokens per second
4.35.456.129 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  88064, progress = 0.37, t =  12.22 s / 7207.24 tokens per second
4.35.758.592 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  90112, progress = 0.38, t =  12.53 s / 7188.97 tokens per second
4.36.077.665 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  92160, progress = 0.38, t =  12.84 s / 7177.70 tokens per second
4.36.382.957 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  94208, progress = 0.39, t =  13.16 s / 7159.81 tokens per second
4.36.689.294 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  96256, progress = 0.40, t =  13.46 s / 7149.26 tokens per second
4.36.999.596 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  98304, progress = 0.41, t =  13.77 s / 7137.87 tokens per second
4.37.309.763 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 100352, progress = 0.42, t =  14.08 s / 7125.48 tokens per second
4.37.622.108 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 102400, progress = 0.43, t =  14.39 s / 7113.79 tokens per second
4.37.934.413 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 104448, progress = 0.44, t =  14.71 s / 7101.76 tokens per second
4.38.247.836 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 106496, progress = 0.44, t =  15.02 s / 7090.24 tokens per second
4.38.562.402 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 108544, progress = 0.45, t =  15.33 s / 7078.83 tokens per second
4.38.878.811 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 110592, progress = 0.46, t =  15.65 s / 7066.63 tokens per second
4.39.197.079 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 112640, progress = 0.47, t =  15.97 s / 7054.98 tokens per second
4.39.524.019 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 114688, progress = 0.48, t =  16.29 s / 7039.00 tokens per second
4.39.850.686 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 116736, progress = 0.49, t =  16.62 s / 7025.55 tokens per second
4.40.176.456 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 118784, progress = 0.50, t =  16.94 s / 7010.18 tokens per second
4.40.512.788 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 120832, progress = 0.50, t =  17.28 s / 6992.66 tokens per second
4.40.852.342 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 122880, progress = 0.51, t =  17.62 s / 6975.75 tokens per second
4.41.184.212 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 124928, progress = 0.52, t =  17.95 s / 6959.81 tokens per second
4.41.514.430 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 126976, progress = 0.53, t =  18.28 s / 6945.36 tokens per second
4.41.844.539 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 129024, progress = 0.54, t =  18.61 s / 6932.51 tokens per second
4.42.175.292 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 131072, progress = 0.55, t =  18.94 s / 6919.73 tokens per second
4.42.506.673 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 133120, progress = 0.56, t =  19.27 s / 6906.84 tokens per second
4.42.840.859 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 135168, progress = 0.56, t =  19.61 s / 6893.99 tokens per second
4.43.176.517 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 137216, progress = 0.57, t =  19.94 s / 6880.87 tokens per second
4.43.512.848 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 139264, progress = 0.58, t =  20.28 s / 6867.87 tokens per second
4.43.850.590 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 141312, progress = 0.59, t =  20.62 s / 6854.60 tokens per second
4.44.191.786 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 143360, progress = 0.60, t =  20.95 s / 6841.85 tokens per second
4.44.538.695 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 145408, progress = 0.61, t =  21.30 s / 6826.56 tokens per second
4.44.880.417 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 147456, progress = 0.62, t =  21.64 s / 6812.85 tokens per second
4.45.224.424 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 149504, progress = 0.62, t =  21.99 s / 6799.52 tokens per second
4.45.576.296 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 151552, progress = 0.63, t =  22.34 s / 6785.08 tokens per second
4.45.927.741 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 153600, progress = 0.64, t =  22.69 s / 6770.41 tokens per second
4.46.276.561 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 155648, progress = 0.65, t =  23.04 s / 6756.11 tokens per second
4.46.624.773 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 157696, progress = 0.66, t =  23.39 s / 6743.12 tokens per second
4.46.976.504 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 159744, progress = 0.67, t =  23.74 s / 6729.87 tokens per second
4.47.329.781 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 161792, progress = 0.68, t =  24.09 s / 6716.33 tokens per second
4.47.684.682 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 163840, progress = 0.68, t =  24.44 s / 6702.57 tokens per second
4.48.042.780 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 165888, progress = 0.69, t =  24.80 s / 6689.03 tokens per second
4.48.405.172 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 167936, progress = 0.70, t =  25.16 s / 6674.03 tokens per second
4.48.765.191 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 169984, progress = 0.71, t =  25.52 s / 6659.66 tokens per second
4.49.126.083 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 172032, progress = 0.72, t =  25.88 s / 6646.26 tokens per second
4.49.487.839 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 174080, progress = 0.73, t =  26.25 s / 6632.67 tokens per second
4.49.852.683 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 176128, progress = 0.74, t =  26.61 s / 6618.97 tokens per second
4.50.221.614 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 178176, progress = 0.74, t =  26.97 s / 6605.23 tokens per second
4.50.590.222 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 180224, progress = 0.75, t =  27.35 s / 6590.48 tokens per second
4.50.957.851 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 182272, progress = 0.76, t =  27.71 s / 6576.88 tokens per second
4.51.326.806 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 184320, progress = 0.77, t =  28.08 s / 6563.50 tokens per second
4.51.697.965 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 186368, progress = 0.78, t =  28.45 s / 6550.20 tokens per second
4.52.071.706 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 188416, progress = 0.79, t =  28.82 s / 6536.68 tokens per second
4.52.451.373 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 190464, progress = 0.80, t =  29.20 s / 6521.72 tokens per second
4.52.833.335 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 192512, progress = 0.80, t =  29.59 s / 6506.97 tokens per second
4.53.212.087 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 194560, progress = 0.81, t =  29.96 s / 6493.28 tokens per second
4.53.591.662 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 196608, progress = 0.82, t =  30.34 s / 6479.50 tokens per second
4.53.977.235 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 198656, progress = 0.83, t =  30.73 s / 6464.91 tokens per second
4.54.359.631 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 200704, progress = 0.84, t =  31.11 s / 6451.28 tokens per second
4.54.742.644 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 202752, progress = 0.85, t =  31.49 s / 6437.95 tokens per second
4.55.137.635 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 204800, progress = 0.86, t =  31.88 s / 6424.52 tokens per second
4.55.523.296 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 206848, progress = 0.86, t =  32.27 s / 6409.27 tokens per second
4.55.927.238 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 208896, progress = 0.87, t =  32.66 s / 6396.04 tokens per second
4.56.314.364 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 210944, progress = 0.88, t =  33.06 s / 6379.86 tokens per second
4.56.702.022 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 212992, progress = 0.89, t =  33.45 s / 6367.21 tokens per second
4.57.090.302 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 215040, progress = 0.90, t =  33.84 s / 6354.80 tokens per second
4.57.479.503 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 217088, progress = 0.91, t =  34.23 s / 6342.38 tokens per second
4.57.872.259 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 219136, progress = 0.92, t =  34.62 s / 6329.82 tokens per second
4.58.266.578 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 221184, progress = 0.92, t =  35.01 s / 6317.04 tokens per second
4.58.660.853 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 223232, progress = 0.93, t =  35.41 s / 6304.54 tokens per second
4.59.056.549 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 225280, progress = 0.94, t =  35.80 s / 6292.22 tokens per second
4.59.456.394 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 227328, progress = 0.95, t =  36.20 s / 6279.22 tokens per second
4.59.852.208 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 229376, progress = 0.96, t =  36.60 s / 6267.25 tokens per second
5.00.250.931 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 231424, progress = 0.97, t =  37.00 s / 6255.13 tokens per second
5.00.660.101 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 233472, progress = 0.98, t =  37.40 s / 6242.72 tokens per second
5.01.061.823 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 235520, progress = 0.98, t =  37.81 s / 6229.52 tokens per second
5.01.463.671 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 237568, progress = 0.99, t =  38.21 s / 6217.63 tokens per second
5.01.754.669 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 238941, progress = 1.00, t =  38.52 s / 6202.95 tokens per second
5.01.890.339 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens = 239453, progress = 1.00, t =  38.68 s / 6191.06 tokens per second
5.02.157.442 I slot print_timing: id  0 | task 727 | prompt eval time =   38759.42 ms / 239457 tokens (    0.16 ms per token,  6178.03 tokens per second)
5.02.157.444 I slot print_timing: id  0 | task 727 |        eval time =     217.51 ms /    28 tokens (    8.06 ms per token,   124.13 tokens per second)
5.02.157.445 I slot print_timing: id  0 | task 727 |       total time =   38976.93 ms / 239485 tokens
5.02.157.445 I slot print_timing: id  0 | task 727 |    graphs reused =         43
5.02.157.445 I slot print_timing: id  0 | task 727 |   graph reallocs =          0    /     0        (same size) / (changed size)
5.02.157.447 I slot print_timing: id  0 | task 727 | draft acceptance = 0.53846 (   14 accepted /    26 generated), mean len =  2.08
5.02.166.389 I slot      release: id  0 | task 727 | stop processing: n_tokens = 239498, truncated = 0
5.07.468.654 I slot       select: id  0 | task -1 | selected slot by LCP similarity, f_sim_best = 0.279 (> 0.100 thold), f_keep = 0.000
5.07.504.877 W srv         alloc:  - making room for prompt cache entry, removing oldest entry (size = 2223.751 MiB)
5.09.457.434 W srv          stop: cancel task, id_task = 1016

exec
/bin/zsh -lc 'cat run-ab-prod.jsonl' in /Users/rosalandgroves/gsq-review
exec
/bin/zsh -lc 'cat QUALIFICATION_PACKET.md' in /Users/rosalandgroves/gsq-review
exec
/bin/zsh -lc "sed -n '1,60p' ctx262144.log" in /Users/rosalandgroves/gsq-review
 succeeded in 0ms:
{"case": "c1_frame_encode", "ok": true, "passed": 4, "n": 4, "load_error": null, "wall_s": 7.48, "prompt_tokens": 86, "completion_tokens": 790, "reasoning_chars": 2065, "prefill_tps": 130.8, "decode_tps": 192.8, "gpu_mib_peak": 24224, "pss_kb_peak": 7625354, "shared_kb": 110248, "disk_read_delta_b": 35979264, "swap_used_b": 29629861888, "content_sha256": "d783488b24221a621fed29b67028bf331296de3473e72e8ecad2a5de8611ef09"}
{"case": "c2_frame_split", "ok": true, "passed": 4, "n": 4, "load_error": null, "wall_s": 14.87, "prompt_tokens": 109, "completion_tokens": 2813, "reasoning_chars": 9528, "prefill_tps": 732.7, "decode_tps": 192.4, "gpu_mib_peak": 24224, "pss_kb_peak": 7087420, "shared_kb": 110388, "disk_read_delta_b": 113610752, "swap_used_b": 29760897024, "content_sha256": "9ee96dbe2f90fc816eae56e742e81fd9ce011e62bde391daaba7732ed40ce911"}
{"case": "c3_parse_ts_ns", "ok": true, "passed": 4, "n": 4, "load_error": null, "wall_s": 15.2, "prompt_tokens": 124, "completion_tokens": 2816, "reasoning_chars": 7047, "prefill_tps": 752.1, "decode_tps": 188.7, "gpu_mib_peak": 24224, "pss_kb_peak": 7087432, "shared_kb": 110388, "disk_read_delta_b": 105967616, "swap_used_b": 29848657920, "content_sha256": "23f71ec02ca9b1b5db09c7d0ba9eb4f38839b0575cc1bac29fc8ab5a3b157f5d"}
{"case": "c4_merge_intervals", "ok": true, "passed": 5, "n": 5, "load_error": null, "wall_s": 7.55, "prompt_tokens": 84, "completion_tokens": 1412, "reasoning_chars": 3957, "prefill_tps": 551.1, "decode_tps": 193.3, "gpu_mib_peak": 24224, "pss_kb_peak": 6964916, "shared_kb": 110388, "disk_read_delta_b": 62992384, "swap_used_b": 29810196480, "content_sha256": "ea0e312d1671ebe854fc77d1e3cf9fce496f1526a19bfe0a43141857ef48688c"}
{"case": "c5_quantize_budget", "ok": true, "passed": 5, "n": 5, "load_error": null, "wall_s": 3.55, "prompt_tokens": 100, "completion_tokens": 637, "reasoning_chars": 1281, "prefill_tps": 639.4, "decode_tps": 195.9, "gpu_mib_peak": 24224, "pss_kb_peak": 6789926, "shared_kb": 110288, "disk_read_delta_b": 20508672, "swap_used_b": 29535813632, "content_sha256": "fc1b27fdda3ebb97d9b2f72fc12fe7e8281325c9d02bb5d1379438663f4f7f96"}
{"case": "c6_seq_gap", "ok": true, "passed": 4, "n": 4, "load_error": null, "wall_s": 2.9, "prompt_tokens": 87, "completion_tokens": 524, "reasoning_chars": 1212, "prefill_tps": 513.6, "decode_tps": 201.2, "gpu_mib_peak": 24224, "pss_kb_peak": 6789695, "shared_kb": 110288, "disk_read_delta_b": 12165120, "swap_used_b": 29765890048, "content_sha256": "30f25f6af7ee12be4e3845bd4c755639ca985943f77a25742d07c7c09082645b"}
{"case": "c7_crc_hex", "ok": true, "passed": 3, "n": 3, "load_error": null, "wall_s": 2.09, "prompt_tokens": 70, "completion_tokens": 354, "reasoning_chars": 546, "prefill_tps": 407.4, "decode_tps": 194.9, "gpu_mib_peak": 24224, "pss_kb_peak": 6789698, "shared_kb": 110288, "disk_read_delta_b": 14848000, "swap_used_b": 29790752768, "content_sha256": "87cadb9e96ace3ab292d83d0d3efd27497059ddf4d9fd08b63c2fea80b1262f5"}
{"case": "c8_strip_trailing_cr", "ok": true, "passed": 5, "n": 5, "load_error": null, "wall_s": 1.54, "prompt_tokens": 82, "completion_tokens": 245, "reasoning_chars": 523, "prefill_tps": 457.7, "decode_tps": 194.2, "gpu_mib_peak": 24224, "pss_kb_peak": 6789698, "shared_kb": 110288, "disk_read_delta_b": 10981376, "swap_used_b": 29786046464, "content_sha256": "5b6123108d075c333ae4036e8cfae94ac95dd4e53c121c8c96386401397c2373"}
{"case": "h1_ledger_parse", "ok": true, "passed": 10, "n": 10, "load_error": null, "wall_s": 22.6, "prompt_tokens": 276, "completion_tokens": 4269, "reasoning_chars": 13523, "prefill_tps": 1132.6, "decode_tps": 192.8, "gpu_mib_peak": 24224, "pss_kb_peak": 6789927, "shared_kb": 110288, "disk_read_delta_b": 158265344, "swap_used_b": 26720391168, "content_sha256": "829135ac623b5eb7ac0294b68194047be5993fdcb6f02e95dc11b49c209c3476"}
{"case": "h2_window_reduce", "ok": true, "passed": 6, "n": 6, "load_error": null, "wall_s": 6.32, "prompt_tokens": 225, "completion_tokens": 1143, "reasoning_chars": 2624, "prefill_tps": 990.0, "decode_tps": 195.1, "gpu_mib_peak": 24224, "pss_kb_peak": 6445559, "shared_kb": 110288, "disk_read_delta_b": 43864064, "swap_used_b": 27058806784, "content_sha256": "86633ed16f2ee94282ff28b18b81c24d5e7682965e2dc10cef79a48cd5c69a1b"}
{"case": "e1_accept_timeout", "ok": true, "fix_line": "FIX: except (TimeoutError, socket.timeout):", "fix_ok": true, "why_ok": true, "wall_s": 37.65, "prompt_tokens": 428, "completion_tokens": 7158, "reasoning_tokens_est": 7162, "finish": "stop", "prefill_tps": 1423.2, "decode_tps": 192.8, "gpu_mib_peak": 24224, "disk_read_delta_b": 213016576, "content_sha256": "a80cd26b6423e3a336ece9ef51894e830e6a7cd2dc18b6a844fed9cf4a87dd21"}
{"case": "t1_toolcall", "ok": true, "detail": "read_file ['path']", "wall_s": 0.64, "prompt_tokens": 250, "completion_tokens": 44, "finish": "tool_calls"}
{"case": "L1_123k_retrieval", "ok": true, "needles_hit": 3, "of": 3, "wall_s": 26.32, "prompt_tokens": 123328, "completion_tokens": 94, "prefill_tps": 4822.5, "decode_tps": 158.1, "gpu_mib_peak": 24224, "disk_read_delta_b": 2681495552, "swap_used_b": 27715821568, "finish": "stop"}
{"case": "H1_123k_5needle", "ok": true, "needles_hit": 5, "of": 5, "wall_s": 18.23, "prompt_tokens": 123311, "completion_tokens": 118, "prefill_tps": 8128.5, "decode_tps": 162.3, "gpu_mib_peak": 24224, "disk_read_delta_b": 348803072, "swap_used_b": 28038242304, "finish": "stop"}
{"case": "a1_exact", "ok": true, "answer": "142879", "expect": "142879", "wall_s": 32.04, "completion_tokens": 5620, "reasoning_chars": 9544, "finish": "stop"}
{"case": "a2_exact", "ok": true, "answer": "968678", "expect": "968678", "wall_s": 4.88, "completion_tokens": 907, "reasoning_chars": 2057, "finish": "stop"}
{"case": "v1_digit", "ok": true, "answer_got": "7", "wall_s": 0.96, "completion_tokens": 42, "prompt_tokens": 1061}

 succeeded in 0ms:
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

 succeeded in 0ms:
0.00.094.238 I srv  llama_server: initializing ...
0.00.094.246 I cmn  common_param: common_params_print_info: verbosity = 3 (adjust with the `-lv N` CLI arg)
0.00.095.345 W srv  server_setup: security: no API key is set and CORS allows all origins (see https://github.com/ggml-org/llama.cpp/pull/25655)
0.00.098.933 I srv    load_model: loading model '/home/joe/models/gsq-iq3/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf'
0.01.899.773 I cmn          init: llama threadpool init, n_threads = 8
0.01.965.527 I common_speculative_init_result: creating MTP draft context against the target model '/home/joe/models/gsq-iq3/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf'
0.02.667.246 I srv    load_model: loaded multimodal model, '/home/joe/models/gsq-iq3/mmproj-Qwen4-35B-A3B-BF16.gguf'
0.02.667.251 I srv    load_model: initializing, n_slots = 1, n_ctx_slot = 262144, kv_unified = 'false'
0.02.712.042 W srv          init: chat template supports preserving reasoning, it is enabled by default (may use more tokens, disable via --no-reasoning-preserve)
0.02.712.052 I srv  server_run_i: model loaded
0.02.712.111 I srv  server_on_li: listening on http://127.0.0.1:18999
3.27.441.658 I slot       select: id  0 | task -1 | selected slot by LRU, n_tokens = 0, t_last = -1
3.27.441.741 I slot launch_slot_: id  0 | task 512 | processing task, is_child = 0
3.30.712.949 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  24590, progress = 0.26, t =   3.24 s / 7591.09 tokens per second
3.30.986.418 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  26638, progress = 0.28, t =   3.51 s / 7585.41 tokens per second
3.31.264.357 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  28686, progress = 0.31, t =   3.79 s / 7570.79 tokens per second
3.31.545.897 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  30734, progress = 0.33, t =   4.07 s / 7552.04 tokens per second
3.31.828.740 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  32782, progress = 0.35, t =   4.35 s / 7531.74 tokens per second
3.32.097.116 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  34830, progress = 0.37, t =   4.62 s / 7534.99 tokens per second
3.32.367.020 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  36878, progress = 0.39, t =   4.89 s / 7538.36 tokens per second
3.32.637.826 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  38926, progress = 0.42, t =   5.16 s / 7540.27 tokens per second
3.32.910.455 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  40974, progress = 0.44, t =   5.43 s / 7539.40 tokens per second
3.33.183.599 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  43022, progress = 0.46, t =   5.71 s / 7538.12 tokens per second
3.33.458.626 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  45070, progress = 0.48, t =   5.98 s / 7534.29 tokens per second
3.33.737.422 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  47118, progress = 0.50, t =   6.26 s / 7526.87 tokens per second
3.34.017.150 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  49166, progress = 0.52, t =   6.54 s / 7518.40 tokens per second
3.34.297.252 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  51214, progress = 0.55, t =   6.82 s / 7510.24 tokens per second
3.34.578.616 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  53262, progress = 0.57, t =   7.10 s / 7501.82 tokens per second
3.34.860.481 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  55310, progress = 0.59, t =   7.38 s / 7492.46 tokens per second
3.35.143.415 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  57358, progress = 0.61, t =   7.66 s / 7483.86 tokens per second
3.35.427.365 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  59406, progress = 0.63, t =   7.95 s / 7474.07 tokens per second
3.35.712.626 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  61454, progress = 0.66, t =   8.23 s / 7464.53 tokens per second
3.35.998.952 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  63502, progress = 0.68, t =   8.52 s / 7454.21 tokens per second
3.36.286.817 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  65550, progress = 0.70, t =   8.81 s / 7443.59 tokens per second
3.36.574.737 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  67598, progress = 0.72, t =   9.09 s / 7432.61 tokens per second
3.36.863.837 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  69646, progress = 0.74, t =   9.38 s / 7422.61 tokens per second
3.37.154.382 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  71694, progress = 0.76, t =   9.67 s / 7411.83 tokens per second
3.37.447.464 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  73742, progress = 0.79, t =   9.97 s / 7399.77 tokens per second
3.37.742.565 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  75790, progress = 0.81, t =  10.26 s / 7387.11 tokens per second
3.38.038.193 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  77838, progress = 0.83, t =  10.56 s / 7374.15 tokens per second
3.38.334.732 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  79886, progress = 0.85, t =  10.85 s / 7361.67 tokens per second
3.38.633.482 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  81934, progress = 0.87, t =  11.15 s / 7348.64 tokens per second
3.38.933.493 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  83982, progress = 0.90, t =  11.45 s / 7335.26 tokens per second
3.39.234.432 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  86030, progress = 0.92, t =  11.75 s / 7321.90 tokens per second
3.39.537.144 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  88078, progress = 0.94, t =  12.05 s / 7308.25 tokens per second
3.39.842.049 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  90126, progress = 0.96, t =  12.36 s / 7293.79 tokens per second
3.40.146.772 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  92174, progress = 0.98, t =  12.66 s / 7279.98 tokens per second
3.40.325.350 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  93228, progress = 0.99, t =  12.86 s / 7247.80 tokens per second
3.40.431.266 I slot print_timing: id  0 | task 512 | prompt processing, n_tokens =  93740, progress = 1.00, t =  12.97 s / 7229.25 tokens per second
3.40.670.061 I slot print_timing: id  0 | task 512 | prompt eval time =   13034.59 ms / 93744 tokens (    0.14 ms per token,  7191.94 tokens per second)
3.40.670.063 I slot print_timing: id  0 | task 512 |        eval time =     193.71 ms /    31 tokens (    6.46 ms per token,   154.87 tokens per second)
3.40.670.064 I slot print_timing: id  0 | task 512 |       total time =   13228.30 ms / 93775 tokens
3.40.670.064 I slot print_timing: id  0 | task 512 |    graphs reused =         12
3.40.670.064 I slot print_timing: id  0 | task 512 |   graph reallocs =          0    /     0        (same size) / (changed size)
3.40.670.066 I slot print_timing: id  0 | task 512 | draft acceptance = 0.69231 (   18 accepted /    26 generated), mean len =  2.38
3.40.670.781 I slot      release: id  0 | task 512 | stop processing: n_tokens = 93775, truncated = 0
3.46.669.500 I slot       select: id  0 | task -1 | selected slot by LCP similarity, f_sim_best = 0.500 (> 0.100 thold), f_keep = 0.386
3.47.408.530 I slot launch_slot_: id  0 | task 623 | processing task, is_child = 0
3.50.516.910 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  24576, progress = 0.34, t =   3.08 s / 7989.54 tokens per second
3.50.790.631 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  26624, progress = 0.37, t =   3.35 s / 7948.63 tokens per second

exec
/bin/zsh -lc 'ls -la' in /Users/rosalandgroves/gsq-review
 succeeded in 0ms:
total 304
drwxr-xr-x  12 rosalandgroves  staff    384 Dec  7 02:16 .
drwxr-x---+ 48 rosalandgroves  staff   1536 Dec  7 02:11 ..
-rw-r--r--   1 rosalandgroves  staff   9652 Dec  7 02:09 QUALIFICATION_PACKET.md
-rw-r--r--   1 rosalandgroves  staff  31287 Dec  7 01:41 ctx262144.log
-rw-r--r--   1 rosalandgroves  staff   1246 Dec  7 02:06 final-131072-d2.log
-rw-r--r--   1 rosalandgroves  staff  14593 Dec  7 02:11 gsq-review.tgz
-rw-r--r--   1 rosalandgroves  staff  57450 Dec  7 02:16 macair-review.md
-rw-r--r--   1 rosalandgroves  staff    929 Dec  7 01:19 mtp-d2.json
-rw-r--r--   1 rosalandgroves  staff    926 Dec  7 01:19 mtp-d3.json
-rw-r--r--   1 rosalandgroves  staff    935 Dec  7 01:19 mtp-off.json
-rw-r--r--   1 rosalandgroves  staff   5751 Dec  7 02:11 run-ab-gsq.jsonl
-rw-r--r--   1 rosalandgroves  staff   5848 Dec  7 02:11 run-ab-prod.jsonl

exec
/bin/zsh -lc "sed -n '60,115p' ctx262144.log" in /Users/rosalandgroves/gsq-review
 succeeded in 0ms:
3.50.790.631 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  26624, progress = 0.37, t =   3.35 s / 7948.63 tokens per second
3.51.069.030 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  28672, progress = 0.40, t =   3.63 s / 7906.13 tokens per second
3.51.350.819 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  30720, progress = 0.42, t =   3.91 s / 7861.23 tokens per second
3.51.632.430 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  32768, progress = 0.45, t =   4.19 s / 7820.34 tokens per second
3.51.900.122 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  34816, progress = 0.48, t =   4.46 s / 7808.03 tokens per second
3.52.186.744 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  36864, progress = 0.51, t =   4.74 s / 7770.28 tokens per second
3.52.459.032 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  38912, progress = 0.54, t =   5.02 s / 7756.94 tokens per second
3.52.734.023 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  40960, progress = 0.57, t =   5.29 s / 7740.87 tokens per second
3.53.008.459 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  43008, progress = 0.59, t =   5.57 s / 7728.15 tokens per second
3.53.284.041 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  45056, progress = 0.62, t =   5.84 s / 7714.63 tokens per second
3.53.561.341 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  47104, progress = 0.65, t =   6.12 s / 7700.55 tokens per second
3.53.839.680 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  49152, progress = 0.68, t =   6.39 s / 7686.35 tokens per second
3.54.119.478 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  51200, progress = 0.71, t =   6.67 s / 7671.08 tokens per second
3.54.399.623 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  53248, progress = 0.74, t =   6.95 s / 7656.55 tokens per second
3.54.680.698 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  55296, progress = 0.76, t =   7.23 s / 7642.86 tokens per second
3.54.963.046 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  57344, progress = 0.79, t =   7.52 s / 7628.80 tokens per second
3.55.246.566 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  59392, progress = 0.82, t =   7.80 s / 7613.93 tokens per second
3.55.530.899 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  61440, progress = 0.85, t =   8.08 s / 7600.09 tokens per second
3.55.816.683 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  63488, progress = 0.88, t =   8.37 s / 7585.37 tokens per second
3.56.102.923 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  65536, progress = 0.91, t =   8.66 s / 7571.32 tokens per second
3.56.390.204 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  67584, progress = 0.93, t =   8.94 s / 7557.32 tokens per second
3.56.679.365 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  69632, progress = 0.96, t =   9.23 s / 7543.07 tokens per second
3.56.970.757 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  71680, progress = 0.99, t =   9.52 s / 7528.00 tokens per second
3.57.032.954 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  71828, progress = 0.99, t =   9.61 s / 7471.92 tokens per second
3.57.192.622 I slot print_timing: id  0 | task 623 | prompt processing, n_tokens =  72340, progress = 1.00, t =   9.76 s / 7409.97 tokens per second
3.57.488.406 I slot print_timing: id  0 | task 623 | prompt eval time =    9867.14 ms / 72344 tokens (    0.14 ms per token,  7331.81 tokens per second)
3.57.488.408 I slot print_timing: id  0 | task 623 |        eval time =     212.41 ms /    49 tokens (    4.43 ms per token,   225.98 tokens per second)
3.57.488.409 I slot print_timing: id  0 | task 623 |       total time =   10079.55 ms / 72393 tokens
3.57.488.409 I slot print_timing: id  0 | task 623 |    graphs reused =         31
3.57.488.410 I slot print_timing: id  0 | task 623 |   graph reallocs =          0    /     0        (same size) / (changed size)
3.57.488.411 I slot print_timing: id  0 | task 623 | draft acceptance = 0.70000 (   28 accepted /    40 generated), mean len =  2.40
3.57.495.959 I slot      release: id  0 | task 623 | stop processing: n_tokens = 72406, truncated = 0
4.04.910.493 I slot       select: id  0 | task -1 | selected slot by LCP similarity, f_sim_best = 0.151 (> 0.100 thold), f_keep = 0.500
4.06.169.075 W srv          stop: cancel task, id_task = 728
4.06.974.573 W srv          stop: cancel task, id_task = 729
4.07.772.198 W srv          stop: cancel task, id_task = 731
4.08.582.783 W srv          stop: cancel task, id_task = 733
4.09.393.549 W srv          stop: cancel task, id_task = 735
4.10.207.773 W srv          stop: cancel task, id_task = 737
4.11.011.170 W srv          stop: cancel task, id_task = 739
4.11.819.062 W srv          stop: cancel task, id_task = 741
4.12.629.973 W srv          stop: cancel task, id_task = 743
4.13.435.507 W srv          stop: cancel task, id_task = 745
4.14.248.580 W srv          stop: cancel task, id_task = 747
4.15.048.765 W srv          stop: cancel task, id_task = 749
4.15.856.296 W srv          stop: cancel task, id_task = 751
4.16.671.317 W srv          stop: cancel task, id_task = 753
4.17.475.971 W srv          stop: cancel task, id_task = 755
4.18.299.218 W srv          stop: cancel task, id_task = 757
4.19.121.515 W srv          stop: cancel task, id_task = 759
4.19.930.254 W srv          stop: cancel task, id_task = 761
4.20.744.805 W srv          stop: cancel task, id_task = 763
4.21.558.090 W srv          stop: cancel task, id_task = 765
4.22.408.284 W srv          stop: cancel task, id_task = 767
4.23.180.332 I slot launch_slot_: id  0 | task 727 | processing task, is_child = 0
4.26.297.985 I slot print_timing: id  0 | task 727 | prompt processing, n_tokens =  22528, progress = 0.09, t =   3.09 s / 7298.99 tokens per second

exec
/bin/zsh -lc "python3 -c 'import json,statistics; from pathlib import Path
for f in [\"run-ab-gsq.jsonl\",\"run-ab-prod.jsonl\"]:
 r=[json.loads(x) for x in Path(f).read_text().splitlines()]; print(f)
 for k in [\"wall_s\",\"prompt_tokens\",\"completion_tokens\",\"reasoning_chars\",\"disk_read_delta_b\"]: print(k,sum(x.get(k,0) for x in r),\"coverage\",sum(k in x for x in r))
 for k in [\"prefill_tps\",\"decode_tps\"]: print(k,statistics.median(x[k] for x in r if k in x))
 print(\"pss MiB\",max(x.get(\"pss_kb_peak\",0) for x in r)/1024)
for f in [\"mtp-off.json\",\"mtp-d2.json\",\"mtp-d3.json\"]:
 r=json.loads(Path(f).read_text()); print(f,\"median\",statistics.median(x[\"decode_tps\"] for x in r[\"runs\"]),\"accept\",[(x[\"draft_accept\"]/x[\"draft_total\"] if x[\"draft_total\"] else None) for x in r[\"runs\"]])
print(\"d2 gain\",(221.22064443175518/192.5167133516557-1)*100,\"d3\",(183.2461390110231/192.5167133516557-1)*100)
'" in /Users/rosalandgroves/gsq-review
 succeeded in 0ms:
python3: warning: confstr() failed with code 5: couldn't get path of DARWIN_USER_TEMP_DIR; using /tmp instead
python3: error: couldn't create cache file '/tmp/xcrun_db-4MwWVBLN' (errno=Operation not permitted)
python3: warning: confstr() failed with code 5: couldn't get path of DARWIN_USER_TEMP_DIR; using /tmp instead
python3: error: couldn't create cache file '/tmp/xcrun_db-1k2IAse9' (errno=Operation not permitted)
run-ab-gsq.jsonl
wall_s 188.83 coverage 17
prompt_tokens 249621 coverage 15
completion_tokens 26694 coverage 17
reasoning_chars 41044 coverage 12
disk_read_delta_b 0 coverage 13
prefill_tps 1218.1
decode_tps 184.7
pss MiB 5819.0087890625
run-ab-prod.jsonl
wall_s 204.82 coverage 17
prompt_tokens 249621 coverage 15
completion_tokens 28986 coverage 17
reasoning_chars 53907 coverage 12
disk_read_delta_b 3822497792 coverage 13
prefill_tps 732.7
decode_tps 192.8
pss MiB 7446.634765625
mtp-off.json median 192.5167133516557 accept [None, None, None]
mtp-d2.json median 221.22064443175518 accept [0.5439672801635992, 0.5714285714285714, 0.5019607843137255]
mtp-d3.json median 183.2461390110231 accept [0.4296407185628742, 0.35444743935309975, 0.3572395128552097]
d2 gain 14.909838517587914 d3 -4.815464683161686

codex
**Do not promote is justified; several supporting claims exceed the supplied evidence.** I read the packet, including its correction, and all six raw files. Nothing was modified.

1. **Claims the raw evidence does not establish**

   - **Exact correctness failure and reproducibility:** `run-ab-gsq.jsonl`, case `h1_ledger_parse`, establishes `ok=false`, `passed=9`, `n=10`, and `load_error=null`; production records `10/10`. Neither file contains subtest outputs, generated code, extraction logic, or a rerun. Thus `COUNT: 3`, the proposed counting mechanism, and “reproduced” remain packet assertions. The candidate’s `h1` record has **no `finish` field**, so the claimed `finish=stop` is also unverified.
   - **Matched configuration:** the JSONLs omit request bodies, sampling parameters, effort, context configuration, and suite contents. Matching recorded token counts does not establish identical prompts or settings.
   - **MTP disabled during A/B:** neither JSONL records speculative configuration or draft counters. Absence of fields from these summaries cannot prove speculation was disabled.
   - **Artifact provenance and attachment:** the six files do not verify hashes, repository/build revisions, GPU assignment, BF16 table mapping, or expert residency. `ctx262144.log` verifies the model path, MTP-context creation, and `n_ctx_slot=262144`.
   - **Corrected operational diagnosis:** kernel OOM records, cgroup measurements, five-request retest, and health checks appear only in the packet. `ctx262144.log` ends with cache eviction and task cancellation; those lines alone prove neither process death nor its cause. “Never unstable,” sustained host-memory requirements, and unrestricted “262144 is qualified” overstate what these raw files establish.
   - **Resource attribution:** `disk_read_delta_b` does not identify NVMe hardware or Engram faults. `swap_used_b` lacks documented scope and cannot establish production-specific swap or cgroup pressure.

2. **Arithmetic and metric issues**

   - A/B pass counts, wall sums, completion totals, reported medians, and sampled PSS/VRAM maxima reconcile.
   - “Total” prompt tokens cover **15/17 records**, reasoning characters **12/17**, and disk reads **13/17** in each JSONL. Missing fields must not silently become measured zeros.
   - `mtp-d3.json` gives `decode_median=183.25`; the underlying median is **183.246139**, conventionally **183.3** to one decimal, not 183.2. The −4.8% remains correct.
   - Both A/B files record long prompts as **123,328** and **123,311**, not 123,327 and 123,310.
   - `ctx262144.log`, task 727, records **239,457 evaluated prompt tokens** and release `n_tokens=239498`; **239,471** is not recorded there. The logged 6,178.03 prefill rate and 53.846% acceptance reconcile.
   - Exact two-sided McNemar **p=1.0** is correct for one discordant pair; it establishes neither equivalence nor inferiority. Twenty repeats per side is not inherently sufficient without a defined non-inferiority margin and power calculation.

3. **MTP findings**

   **Supported narrowly:** across these three runs, depth 2 improves median decode **14.91%**; depth 3 reduces it **4.82%**. Acceptance ranges reconcile.

   **The blanket slowdown claim is misleading:** depth-3 `wall_total=8.85` is **10.2% lower** than off’s 9.85 seconds, and depth 3 beats off on `prompt_idx=2` decode. All nine runs end `finish=length`. Prompt identities, greedy settings, repeats, and direct verification-cost measurements are absent; the proposed causal explanation is unproven.

4. **Promotion decision**

   **Yes—retain production pending qualification.** The recorded correctness shortfall and unmeasured intended deployment configuration fail to demonstrate the owner’s equivalence gate. This does not prove intrinsic candidate inferiority; the withdrawn VRAM hypothesis should not support rejection.

5. **Single most important missing measurement**

   **The paired engineering-correctness difference for the actual depth-2 deployment configuration**, measured through repeated, interleaved runs under matched memory budgets, retaining generated code and per-subtest outputs. That directly tests the promotion gate and makes the ledger failure independently auditable.
tokens used
50,257
**Do not promote is justified; several supporting claims exceed the supplied evidence.** I read the packet, including its correction, and all six raw files. Nothing was modified.

1. **Claims the raw evidence does not establish**

   - **Exact correctness failure and reproducibility:** `run-ab-gsq.jsonl`, case `h1_ledger_parse`, establishes `ok=false`, `passed=9`, `n=10`, and `load_error=null`; production records `10/10`. Neither file contains subtest outputs, generated code, extraction logic, or a rerun. Thus `COUNT: 3`, the proposed counting mechanism, and “reproduced” remain packet assertions. The candidate’s `h1` record has **no `finish` field**, so the claimed `finish=stop` is also unverified.
   - **Matched configuration:** the JSONLs omit request bodies, sampling parameters, effort, context configuration, and suite contents. Matching recorded token counts does not establish identical prompts or settings.
   - **MTP disabled during A/B:** neither JSONL records speculative configuration or draft counters. Absence of fields from these summaries cannot prove speculation was disabled.
   - **Artifact provenance and attachment:** the six files do not verify hashes, repository/build revisions, GPU assignment, BF16 table mapping, or expert residency. `ctx262144.log` verifies the model path, MTP-context creation, and `n_ctx_slot=262144`.
   - **Corrected operational diagnosis:** kernel OOM records, cgroup measurements, five-request retest, and health checks appear only in the packet. `ctx262144.log` ends with cache eviction and task cancellation; those lines alone prove neither process death nor its cause. “Never unstable,” sustained host-memory requirements, and unrestricted “262144 is qualified” overstate what these raw files establish.
   - **Resource attribution:** `disk_read_delta_b` does not identify NVMe hardware or Engram faults. `swap_used_b` lacks documented scope and cannot establish production-specific swap or cgroup pressure.

2. **Arithmetic and metric issues**

   - A/B pass counts, wall sums, completion totals, reported medians, and sampled PSS/VRAM maxima reconcile.
   - “Total” prompt tokens cover **15/17 records**, reasoning characters **12/17**, and disk reads **13/17** in each JSONL. Missing fields must not silently become measured zeros.
   - `mtp-d3.json` gives `decode_median=183.25`; the underlying median is **183.246139**, conventionally **183.3** to one decimal, not 183.2. The −4.8% remains correct.
   - Both A/B files record long prompts as **123,328** and **123,311**, not 123,327 and 123,310.
   - `ctx262144.log`, task 727, records **239,457 evaluated prompt tokens** and release `n_tokens=239498`; **239,471** is not recorded there. The logged 6,178.03 prefill rate and 53.846% acceptance reconcile.
   - Exact two-sided McNemar **p=1.0** is correct for one discordant pair; it establishes neither equivalence nor inferiority. Twenty repeats per side is not inherently sufficient without a defined non-inferiority margin and power calculation.

3. **MTP findings**

   **Supported narrowly:** across these three runs, depth 2 improves median decode **14.91%**; depth 3 reduces it **4.82%**. Acceptance ranges reconcile.

   **The blanket slowdown claim is misleading:** depth-3 `wall_total=8.85` is **10.2% lower** than off’s 9.85 seconds, and depth 3 beats off on `prompt_idx=2` decode. All nine runs end `finish=length`. Prompt identities, greedy settings, repeats, and direct verification-cost measurements are absent; the proposed causal explanation is unproven.

4. **Promotion decision**

   **Yes—retain production pending qualification.** The recorded correctness shortfall and unmeasured intended deployment configuration fail to demonstrate the owner’s equivalence gate. This does not prove intrinsic candidate inferiority; the withdrawn VRAM hypothesis should not support rejection.

5. **Single most important missing measurement**

   **The paired engineering-correctness difference for the actual depth-2 deployment configuration**, measured through repeated, interleaved runs under matched memory budgets, retaining generated code and per-subtest outputs. That directly tests the promotion gate and makes the ledger failure independently auditable.
