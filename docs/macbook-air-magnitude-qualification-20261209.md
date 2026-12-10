# MacBook Air M3 16 GB — Magnitude 0.3.24 qualification vs the MLX baseline

**Date:** 2026-12-09 (America/New_York)
**Host:** MacBook Air `Mac15,12`, Apple M3 (8-core CPU/GPU), 16 GB unified memory, macOS 27.2.1 (26B131), 228 GB internal SSD
**Status:** both arms measured; MLX baseline preserved and restored; Magnitude stopped at end of session
**Owner directive:** parallel qualification, independent of the RTX 5090 production lane

## 1. Verdict (Arm A, dense 9B)

Magnitude 0.3.24 runs the same 4-bit Qwen3.8-9B lineage as the MLX worker, passes 3/3
Hermes engineering tasks, and is **faster on long prompts** but **~30 % slower on decode**:

| metric | MLX baseline | Magnitude 0.3.24 | winner |
|---|---|---|---|
| decode, short output | 31.1–31.5 tok/s | 20.1–23.8 tok/s | MLX |
| prefill @ 2.5 k prompt | 149 tok/s (cooled) | 204 tok/s | Magnitude 1.4× |
| prefill @ 9.8 k prompt | 136 tok/s (cooled) | 150 tok/s | Magnitude 1.1× |
| prefill @ 19.7 k prompt | 107 tok/s (cooled) | 198 tok/s | Magnitude 1.9× |
| prefill @ 39.4 k prompt | 99 tok/s | 118 tok/s | Magnitude 1.2× |
| usable context verified | 19.7 k and 39.4 k actual tokens | 19.7 k and 39.4 k actual tokens | tie |
| 5-case semantic | 4/5 | 4/5 (same case fails) | tie |
| coding task (executed tests) | pass | pass | tie |
| structured JSON | pass | pass | tie |
| Hermes task, mean wall | 52.7 s | 68.3 s | MLX |
| Hermes tokens/accepted task | 56,450 | 64,631 | MLX |
| process footprint (32 k KV) | 6,619 MB | 5,847 MB | Magnitude |

Both engines fail the same character-reversal probe; neither is a quality upgrade on the
9B dense lineage. **Magnitude is not a drop-in replacement for short-turn engineering work,
but it is the better long-context runtime on this host.** Arm B (Qwen4-35B-A3B) is a different
trade: 5/5 semantic probes at 6.3 tok/s and 3.3 accepted tasks/hour (section 9). The production
recommendation is section 10.

## 2. Preserved baseline (MLX)

Recorded before any Magnitude install, and restored after Arm A with byte-identical argv.

- **Model:** `keXjos/Qwen3.8-9B-mlx-4Bit`, HF repo revision `3833d0220ac862d6de38448c0cd414bd2ca29d00`,
  4.7 GB in `~/.cache/huggingface/hub`. Base lineage `empero-ai/Qwen3.8-9B-Distill` (apache-2.0).
- **Runtime:** `~/mlx312` venv, Python 3.12.16, `mlx` 0.32.5, `mlx-lm` 0.32.2.
  (`~/mlxq-venv` is a separate Python 3.9 environment with mlx 0.29.3 / mlx-lm 0.29.1; it is **not**
  the serving runtime — earlier notes that quoted 0.29.x were reading the wrong venv.)
- **Serving argv:** `python -m mlx_lm server --model keXjos/Qwen3.8-9B-mlx-4Bit --host 127.0.0.1
  --port 10240 --max-tokens 4096 --temp 0.0 --prompt-cache-size 4 --chat-template-args
  {"enable_thinking": false}`.
- **Endpoint:** `http://127.0.0.1:10240/v1`. Hermes profile `mac-air-worker` (5090FE) reaches it through
  `http://127.0.0.1:10241/v1`; `context_length: 32768`, model `keXjos/Qwen3.8-9B-mlx-4Bit`.
- **Reasoning:** chat-template `enable_thinking: false`; no separate reasoning budget.
- **Measured memory:** `footprint -p <server>` 6,619 MB total, 6,273 MB IOAccelerator (Metal), at the
  state observed just after a 32 k-token request. Owner reference of 5.66 GB is consistent with the model plus a
  4 k KV state; the extra ~0.8 GB is KV growth at 32 k.
- **Measured throughput:** 31.1–31.5 decode tok/s (short outputs, warm cache); warm TTFT 0.117 s;
  prefill 149 tok/s @ 2.5 k, 152 @ 5.0 k, 136 @ 9.8 k, 107 @ 19.7 k (cooled, section 5.1), 99 @ 39.4 k.
- **Swap and compressor (cumulative counters at the edges of that first suite):** swap used 1.72 GB
  before the 32 k request and 3.57 GB after; the compressor held 6.3 GB at the start and 0.5 GB at the end. Machine-wide pageouts moved
  from 34,801 to 36,635 and did not scale with the prompt.

The owner-supplied reference (≈19.3 tok/s, 5/5 semantic, 5.66 GB, 4096 KV limit, thinking disabled)
does not exist as an on-disk receipt on either host. Hindsight (2026-12-09) records “3.12.16 + mlx
0.32.5/mlx_lm 0.32.2 with 19.3 tok/s and 5/5 correct with `--max-kv-size 4096` + enable_thinking=false”.
**Divergence:** the live server captured at session start ran `--max-tokens 4096` and had **no**
`--max-kv-size` flag, so its KV was not limited to 4 k; that is why a 32 k request grows the process to
6.6 GB. The live argv was preserved as found, not “corrected” to the remembered flag. The measured
decode rate is higher than 19.3 because it excludes prompt processing and uses 17-token outputs;
end-to-end short turns land near 20–25 tok/s. The 5/5 case set is unknown and was not reproduced — the
five probes used here are fixed in `bench.py` (section 5), and both engines score 4/5 on them.
## 3. Magnitude installation (pinned, isolated, verified)

- **Release verified:** `@magnitudedev/cli@0.3.24`, tag target `bad24739da898b08d6230d94a092d66f797bdffa`,
  published 2026-12-09T22:42:49Z, `prerelease: false` — the newest stable at time of install. The
  benchmark page still advertises “Latest v0.3.20 (Dec 7)”, so the page lags the release feed; the
  release feed was treated as authoritative. 0.3.24 is also the release the owner named.
- **Installer reviewed before execution:** `install.sh` sha256
  `882cbb4c2b099841c19e90be17f6d9c2fe6dc4844c67237bd796ef7267620fe7`, copied to the Mac and hash-checked
  there. It resolves a signed offer from `https://magnitude.dev`, requires the download to come from
  `github.com/magnitudedev/magnitude/releases/download/`, verifies the published sha256, then verifies
  every executable with the Apple Developer ID team requirement before installing.
- **Artifact:** `magnitude-cli-only-darwin-arm64.tar.gz`, 66,945,161 B, sha256
  `6cd91f26c3e704c8debbdd2e20f68003542c7cce569f369863bbad6289912f17`. Installed files are limited to the
  seven names the installer allows (`magnitude`, `magnitude-service`, `desktop-host.node`,
  `update-configuration.json`, `update-trust.json`, `magnitude-command`, `LICENSE`).
- **Isolation:** `~/.magnitude/cli/0.3.24` with `~/.magnitude/bin/magnitude`; no Homebrew (not installed),
  no `sudo`, no package manager, no change to `/usr/bin/python3` (still 3.9.6), no second Hermes gateway,
  no LaunchDaemon (`launchctl list` shows no Magnitude entry). Inference engine artifact
  `icn-base-darwin-arm64` sha256 `83983f82819eba115a7c63677a5b04202840bcf0621dd160164bc78d50a1bd6b`.
- **Pinned:** `~/.magnitude/config.json` carries `"pinnedVersion": "0.3.24"`; `magnitude update status`
  reports “Pinned to Magnitude 0.3.24”.
- **Runtime verified after startup:** `magnitude --version` → `0.3.24`; service reports version 0.3.24,
  revision 95, owner Headless; `/health` → `{"service":"magnitude-acn","version":"0.3.24","revision":95,...}`.
- **Endpoint:** `http://127.0.0.1:10100/inference/v1` (OpenAI-compatible) and
  `/inference/anthropic` (Anthropic-compatible). Port 10100 is distinct from the MLX worker (10240) and
  the Hermes gateway (8642).
- **Metal:** accelerator `Apple M3` with `backend: metal`; `sysctl iogpu.wired_limit_mb` = 0 (macOS default
  wired limit, ~75 % of RAM). Magnitude reported a device budget of 6,730,579,921 B during Arm A.
## 4. Hardware detection and placement, before any download

`magnitude hardware --json` after the MLX server was stopped (so the numbers describe the host, not a
host already holding a 6.6 GB model):

| field | value |
|---|---|
| product / chip | MacBook Air / Apple M3, 8 core, 8 logical CPUs, 4-core CPU pool |
| accelerator | Apple M3, `backend: metal` |
| total unified memory | 17,179,869,184 B (16 GiB) |
| available unified memory | 8,780,136,448 B (8.18 GiB) |
| free model storage | 54,621,614,080 B (50.9 GiB) |
| wired limit | default (`iogpu.wired_limit_mb` = 0) |

With the MLX server resident, Magnitude reported only 667,631,616 B available — the practical proof
that both engines cannot hold a 9B model on this host at once. Every Arm A/B measurement was therefore
run with the other engine stopped.

Placement planner output (no weights downloaded):

| candidate | quant size | required memory | placement | estimated decode |
|---|---|---|---|---|
| Qwen3.8-9B (Arm A) BF16 | 18.41 GB | does not fit, deficit 6.50 GB | — | — |
| Qwen3.8-9B Q4_K_M | 5.78 GB | 9.78 GB (weights 5.14 + ctx 4.23 + 0.42) | device 5.62 GB, host 0, disk 0 | 4.91 t/s @25 k, 4.24 @50 k, 1.97 @262 k |
| Qwen4-35B-A3B NVFP4 (Arm B) | 43.89 GB | 12.07 GB (weights 7.11 + ctx 4.76 + 0.20) | device 6.33 GB, disk 15.64 GB, lookup 21.89 GB | 3.61 t/s @25 k, 3.53 @75 k, 2.91 @393 k |
| Inkling 2 Mini NVFP4 (screened fallback) | 18.90 GB | 12.04 GB (weights 6.66 + ctx 4.98 + 0.40) | device 5.45 GB, disk 13.22 GB | 0.94 t/s @25 k, 0.79 @131 k |

The estimator is **conservative by ~4× on dense resident models**: it predicted 4.9 t/s for the 9B
Q4_K_M, which measured 20–24 t/s. The Qwen4 estimate is not a dense-resident case — 37.5 GB of its
experts must come from the SSD per token — so its 3.6 t/s figure should be read as an order of
magnitude, not as the same 4× pessimism. Inkling 2 Mini is worse despite being smaller: 5.4 B active
parameters over 128 experts against Qwen4's 3 B over 256, so it misses in the expert cache far more
often. **Qwen4-35B-A3B is the better streaming candidate on this host, not the smaller Inkling.**
## 5. Arm A — comparable dense 9B, MLX vs Magnitude

Same lineage, same prompt set, same completion budgets, temperature 0, identical graders. Magnitude
arm: `hf:empero-ai/Qwen3.8-9B-Distill-GGUF/Qwen3.8-9B-Q4_K_M.gguf`, repo revision
`760121cd70bb4c36b2b5ec58eb765e0df5987efe`, file sha256
`df13d66021cef676f82be74053220fd75af6bf2a6a7fb77f5222ab9e50744a7a`, 5,780,090,176 B, served context
262,144, `reasoning_effort: none`. MLX arm: section 2.

| probe | MLX | Magnitude |
|---|---|---|
| capital of Australia | pass, 117.8 s (see note) | pass, 2.5 s |
| 17 × 23 | pass, 1.14 s | pass, 0.50 s |
| reverse “stressed” | **fail**, echoed “stressed” | **fail**, “setderts” |
| tungsten symbol | pass | pass |
| 1 kg feathers vs steel | pass (“equal”) | pass (“equal”) |
| merge-intervals coding task, tests executed | pass, 226 completion tok | pass, 218 completion tok |
| JSON severity/count/tags | pass | pass |

Note: the 117.8 s first MLX probe was contaminated by Magnitude's background model measurement, which
was still running for the first minute of that suite. It is excluded from timing comparisons; later
MLX probes are clean.

Throughput (fixed ~1 k-token prompt, 17-token answers, temperature 0):

| rep | MLX decode | Magnitude decode | MLX TTFT | Magnitude TTFT |
|---|---|---|---|---|
| 1 (cold) | 31.07 tok/s | 21.60 tok/s | 6.925 s | 4.193 s |
| 2 (cached) | 31.34 | 20.11 | 0.117 s | 0.109 s |
| 3 | 31.48 | 23.81 | 0.116 s | **4.348 s** |

Magnitude's third rep re-prefilled the prompt (4.348 s TTFT) even though no request intervened between
the three reps — the cache was evicted rather than displaced by another conversation. For an agent loop
this is the difference between a 0.1 s and a 4.3 s turn start.

Method notes, so the two MLX files cannot be mistaken for cherry-picking: the first MLX suite
(`mlx-baseline.json`) used a 256-token code budget and a grader that compared tuples to lists, so its
coding probe failed on response shape; it was re-run with a 512-token budget and a type-normalising
grader (`mlx-baseline-2.json`), which is the MLX arm used for every comparison here. That first suite's
first probe was also contaminated by Magnitude's background model measurement, and its context rungs
ran while that measurement was still active. Only `mlx-baseline-2.json` is used for timing, and its
prefill numbers are themselves affected by heat (section 5.1).

### 5.1 Thermal state changed the MLX prefill baseline

The MLX numbers in `mlx-baseline-2.json` (121/125/114 tok/s at 2.5/5/9.8 k) were taken immediately after
the first full suite, on a hot chassis. A re-measurement after ~10 minutes idle (`ctxMlx-cool.log`, added
to `raw/`) gives **149/152/136 tok/s** at the same rungs — 20–23 % higher, and matching the first suite's
150/153/150. The verdict table and section 6 use the cooled numbers. At 32 k the first suite (105 tok/s) and the cooled re-measurement
(107 tok/s) agree, so MLX's 32 k prefill weakness is context-length scaling, not heat. Any prefill
comparison on this host has to state the thermal state; this is the same effect section 7 measures
under sustained load.

## 6. Context and reasoning qualification

Progressive ladder with a needle at 50 % depth and an exact-code answer check. “target” is the
requested rung; “prompt tok” is what the server actually received.

| rung | prompt tok | MLX result | MLX wall (prefill t/s) | Magnitude result | Magnitude wall (prefill t/s) |
|---|---|---|---|---|---|
| 4 k | 2,504 | pass | 16.8 s (149) | pass | 12.3 s (204) |
| 8 k | 4,952 | pass | 32.6 s (152) | pass | 27.7 s (179) |
| 16 k | 9,848 | pass | 72.4 s (136) | pass | 65.6 s (150) |
| 32 k | 19,712 | pass | 184.9 s (107) | pass | 99.5 s (198) |
| 64 k | 39,368 | pass | 398.1 s (99) | pass | 332.1 s (118) |

Both engines have real, verified retrieval at 39,368 prompt tokens (the ladder's “64 k” rung — the
filler produces 39 k actual tokens, and the table reports the actual prompt size). The same holds for
“32 k”, which is 19,712 tokens. Magnitude measured 1.1× faster at 9.8 k and 1.9× at 19.7 k; MLX's
prefill degrades more steeply with context. **Caveat:** the ladder prompts share a filler prefix and
per-request cache reuse was not recorded, so these rungs qualify *usable context*, not a cache-controlled
prefill speed; a shared prefix could flatter the later Magnitude rungs. The long-context engineering assignment (follow-up, not yet run at this SHA) is the speed evidence;
this table is the context evidence. 128 k and the advertised 262 k were not attempted: the 64 k rung already drove free pages to
~78 MB and produced one ledger admission refusal followed by a 792 MB cache release in
`~/.magnitude/logs/inference.log`; the owner's stop condition is host responsiveness, not maximum
advertised context. Swap stayed flat at 2.66 GB through the 64 k Magnitude request.

Reasoning (same 40-token riddle, temperature 0):

| setting | completion tokens | wall | content |
|---|---|---|---|
| `reasoning_effort: none` | 5 | 0.94 s | “9 sheep remain.” |
| `reasoning_effort: high` | 310 | 21.6 s | “9 sheep remain.” |
| `high`, `max_tokens: 64` | 64 | 4.9 s | **empty** |

Magnitude advertises `reasoning.supported_efforts: [none, high]`, default `high`, non-mandatory, and
keeps reasoning out of `message.content`. It therefore **does not resolve the thinking-budget trap**:
reasoning tokens are charged to `max_tokens`, so a bounded tool turn with `high` truncates to an empty
content string. It does give an explicit off switch that the MLX worker only has at the chat-template
level. For agent work on this host the correct setting is `reasoning_effort: none`, with `high` reserved
for calls budgeted at ≥1,024 completion tokens.
## 7. Sustained load on a passively cooled chassis

600 s continuous loop, identical coding prompt, `max_tokens: 160`, `reasoning_effort: none`,
38 completed iterations.

| window | wall per request |
|---|---|
| first 3 iterations | 11.45 s, 11.31 s, 10.89 s |
| last 3 iterations | 17.99 s, 18.14 s, 17.95 s |
| median over all 38 | 17.06 s |

Throughput fell to about **63 % of its first-minute value** (wall time rose ~59 %) and stayed there.
`pmset -g therm` reported no thermal or performance warning level either before or after the run, so the
degradation is the sustained steady state, not a firmware throttle event; short bursts overstate this
host's capacity. Inference worker RSS moved only 5,652 → 5,778 MB and swap stayed at ~2.0 GB, so this is
compute/thermal, not memory growth.

Caveat: per-iteration completion-token counts were not recorded, so the wall-time series could carry
some output-length variance. The prompt, temperature and cap were fixed; the first-to-last delta is far
larger than ordinary sampling variance at temperature 0.

Operational consequence: on the MacBook Air, quote the wall-time series, not burst rates — the same
request took 11.3 s before the run and 18.0 s after ten minutes of continuous work.
## 8. Hermes integration and measured engineering productivity

Integration used the **existing** Hermes 0.23.6 install on the Mac and the existing isolated
`macqualification` profile, which was fail-closed at `http://127.0.0.1:9/v1`. Two providers were added
to that profile only: `magnitude` (`http://127.0.0.1:10100/inference/v1`) and `mlx`
(`http://127.0.0.1:10240/v1`). No gateway was started or reconfigured; `mac-air-worker`, the default
profile and the running gateway (PID 1220, up 5 d 21 h) were untouched. Each run selected the engine
with `--provider` / `--model`, so the only variable is the inference engine.

Task, identical for both arms: a git repo at `/tmp/magqual-repo` whose `stats.py` divides by
`len(xs) + 1`; two unit tests fail. Prompt: run the tests, find the bug, fix it, re-run until they pass,
print DONE and the final output. Accepted only if `python3 -m unittest -q` exits 0 **and** `stats.py`
changed.

| run | MLX wall | MLX accepted | Magnitude wall | Magnitude accepted |
|---|---|---|---|---|
| 1 | 99 s | yes | 110 s | yes |
| 2 | 28 s | yes | 48 s | yes |
| 3 | 31 s | yes | 47 s | yes |
| mean | **52.7 s** | 3/3 | 68.3 s | 3/3 |

| productivity | MLX | Magnitude |
|---|---|---|
| accepted tasks/hour | **68.3** | 52.7 |
| API calls per task | 5 / 5 / 5 | 5 / 7 / 5 |
| input tokens per task | 56,178 each | 56,260 / 79,510 / 57,146 |
| output tokens per task | 272 each | 281 / 314 / 381 |
| reasoning tokens | 0 | 0 |
| tokens per accepted task | **56,450** | 64,631 |

Both engines used native tool calls (terminal execution plus a file edit), both fixed the bug, and both
reported DONE truthfully. MLX was deterministic across the three runs; Magnitude took an extra
two-call detour in run 2.

One Hermes defect surfaced under the local model: the file-mutation verifier recorded a failed `patch`
because the path resolved to `/private/tmp/magqual-repo/private/tmp/magqual-repo/stats.py`, i.e. the
absolute path was joined onto the working directory. The model recovered on a later attempt and the fix
landed (`git diff --stat`: 1 file, 1 insertion, 1 deletion), but the verifier warning is a real
path-handling bug worth a separate issue.
## 9. Arm B — Qwen4-35B-A3B NVFP4 with SSD streaming

### 9.1 What the package is

`magnitudedev/Qwen4-35B-A3B-GGUF` rev `8cc98e98b3d032819822cb24e6f1c3053e81af16`, apache-2.0,
45.58 GB across four files:

| file | size | role |
|---|---|---|
| `NVFP4/…00001-of-00002.gguf` | 22.13 GB | 40 layers + embedded MTP head — the weights that compete for residency |
| `NVFP4/…00002-of-00002.gguf` | 21.76 GB | 160 M-row PLE n-gram table, streamed row-by-row on demand |
| `Qwen4-35B-A3B-DFlash2-BF16.gguf` | 0.79 GB | 395 M-param DFlash2 drafter, verification width 8 |
| `mmproj-BF16.gguf` | 0.90 GB | vision projector |

The packaging differs from a normal GGUF in a way that matters here: shard 2 is **not** more experts.
It is the PLE table, read at ~2 KB/token with zero VRAM cost (publisher card, measured). The routed
experts stay in shard 1, and on this host most of shard 1 cannot be resident.

### 9.2 Storage admission, measured before and after

| point | free space |
|---|---|
| after Arm A installed, before Arm B | 50 GiB (53.7 GB) |
| after removing the Arm A model | 50 GiB |
| predicted after 45.58 GB download | ~8 GB |
| **measured after download and assessment** | **14 GiB (15.0 GB)** |

The prediction was pessimistic because APFS reclaimed purgeable space. 15 GB free is enough to run:
the model's own bytes are read-only, swap stayed under 2 GB, and no pageout storm occurred. It is still
the thinnest margin of any configuration in this report, and it is the reason Arm A was deleted first.

### 9.3 Placement and measured performance

`magnitude models show` before download: required 12.07 GB (weights 7.11 + ctx 4.76 + overhead 0.20),
device 6.33 GB, **disk 15.64 GB, lookup disk 21.89 GB**, served context 393,216, estimate 3.61 t/s
@ 25 k.

Measured, `reasoning_effort: none`, temperature 0:

| metric | measured |
|---|---|
| inference-worker footprint | 7,524 MB |
| first request after load | 99 s wall (includes load), 2.54 s TTFT on a 25-token prompt |
| decode | 6.67 / 6.74 / 6.84 tok/s (29-token answers) |
| prefill, ~1.2 k prompt | ~105 tok/s |
| prefill, 2.5 k prompt | 82 tok/s (30.7 s) |
| 5-case semantic | **5/5**, including the character reversal both 9B arms failed |
| coding task, executed tests | pass, 96 completion tokens |
| JSON probe | pass |
| 4 k needle | pass |
| swap during run | 1.87 GB, flat |
| free disk during run | 14 GiB |

The planner's 3.6 t/s estimate was pessimistic by ~1.9×; disk streaming on this NVMe sustains roughly
6.8 t/s decode, about one fifth of the MLX 9B rate, while retaining a better answer profile.

### 9.4 Drafter, measured both ways

Magnitude's own planner **withheld** the drafter for this host: `models show` carries
`drafterWithheld: true`, `drafterWithheldReason: "NotFasterOnThisMachine"`, with `drafterChoice: Auto`.
Asking `models drafter <id> auto` afterwards reports “No drafter is known to work with <id>, so it runs
without one”. Forcing the packaged file as an explicit reference
(`models drafter <id> hf:magnitudedev/Qwen4-35B-A3B-GGUF/Qwen4-35B-A3B-DFlash2-BF16.gguf`) was accepted
and named “Magnitude DFlash2 for Qwen4 35B-A3B”.

Six samples each, 16-token answers, temperature 0:

| drafter | decode tok/s |
|---|---|
| DFlash2 forced | 4.90, 3.67, 3.85, 4.10, 3.91, 3.94 → mean **4.06** |
| none | 6.48, 6.28, 6.28, 6.50, 6.66, 6.37 → mean **6.43** |

Speculation costs **37 %** on this host, matching the planner's own verdict. Decode is
SSD-streaming-bound, so verifying up to eight proposals per step costs more than the accepted drafts
save. The qualified Arm B configuration is therefore **without the drafter**. This also means the
6.67–6.84 t/s in 9.3 was already the no-drafter number (29-token answers); the 6.28–6.66 t/s above are
the same configuration with 16-token answers, and the difference is answer-length sampling noise.

### 9.5 Engineering usefulness

One Hermes run, same fixture and prompt as section 8: **accepted**, 1,093 s (18.2 min), 5 API calls,
55,791 input / 364 output tokens, 56,155 total → **3.3 accepted tasks/hour** and 56,155 tokens per
accepted task, 0 reasoning tokens. Quality was 5/5 on the probes — better than both 9B arms — but task
throughput is ~20× lower than MLX (68.3/h). The bottleneck is prefill of ~56 k input tokens at
82–105 tok/s plus 6.3 t/s decode.

**Verdict:** Qwen4-35B-A3B does work on a 16 GB MacBook Air via SSD streaming, at 6.3 t/s and 3.3
accepted engineering tasks/hour, with better semantic accuracy than the 9B. That is a usable batch or
background worker and not a usable interactive worker.
## 10. Recommendation

**Keep the MLX 9B worker as the MacBook Air production configuration. Do not promote Magnitude as the
default engine, and do not deploy Qwen4-35B-A3B as an interactive worker.**

1. **Production = existing MLX worker, unchanged.** `keXjos/Qwen3.8-9B-mlx-4Bit` on mlx 0.32.5 /
   mlx-lm 0.32.2, `:10240`, thinking disabled. It wins the metric that matters — 68.3 vs 52.7 accepted
   engineering tasks/hour, 31 vs 21 decode tok/s, and identical outputs across the three repeated runs.
   It is already the baseline other work depends on.
2. **Magnitude 0.3.24, pinned, kept as the long-context option, started on demand.** Use it when a task
   needs 32 k–64 k of context and prefill dominates: 1.2–1.9× faster prefill at the 19.7 k and 39.4 k
   rungs of the shared-prefix ladder (retrieval probe, not a cache-controlled benchmark), and a smaller
   footprint (5.85 vs 6.62 GB). Start with `magnitude serve`, point the isolated profile at
   `http://127.0.0.1:10100/inference/v1`, and stop it before starting MLX — with the MLX server resident
   only 0.67 GB (0.62 GiB) is available, so the two cannot coexist.
3. **Qwen4-35B-A3B is a qualified batch worker only.** One more correct answer than the 9B arms on the
   five fixed probes (5/5 vs 4/5), 6.3–6.8 tok/s depending on answer length, 3.3 accepted tasks/hour, 45.6 GB of disk, 15 GB free
   while running. It is suitable for overnight or background work where an 18-minute task is acceptable;
   it is not suitable for agent loops. Run it without the DFlash2 drafter on this host.
4. **Reasoning policy.** `reasoning_effort: none` for every bounded agent turn on both engines.
   `high` only with `max_tokens ≥ 1024`; at 64 tokens it returns empty content. Magnitude does not fix
   the thinking-budget trap, it only makes it switchable.
5. **Do not treat burst numbers as capacity.** With a fixed prompt and cap, wall time per request rose
   from 11.3 s to 18.0 s over ten minutes of continuous work and stayed there. Short probes overstate this
   host; the sustained series in section 7 is the honest capacity signal.

Rollback / restore: `scripts/restart_mlx.sh` reproduces the MLX argv exactly; `magnitude serve` is
started by hand and is not registered at boot. At the end of this session the host was returned to the
baseline state: MLX server up (PID 43550, same argv), Magnitude service stopped, 55 GiB free disk,
`:10241` tunnel to the worker working again.

Open items for a follow-up, not blockers: (a) `magnitude models drafter <id> auto` reports no known drafter for the Qwen4 package after a CLI
pull even though `models show` lists DFlash2 as withheld (`NotFasterOnThisMachine`); an explicit
reference works; (b) Magnitude evicted its prompt cache between two identical consecutive requests in the throughput
probe; (c) the Hermes file-mutation verifier
doubled an absolute path and reported a false failed edit.

The permanent daily registry now tracks this workstream: `registry/frontier-watch.json` pins the
Magnitude release, the Qwen4-35B package, the Arm A GGUF and the MLX baseline, and a zero-model cron
(`frontier_watch.py`, 07:05 America/New_York) prints only upstream changes. Nothing is re-downloaded or
re-qualified without a material revision change.

## Independent review

Claude Code (2.1.341, local subscription) reviewed the report against `raw/` at commit `52aac0c` and
`f82cb33` and found: a mis-stated throughput drop (wall +59 % vs tok/s −37 %), a wrong no-drafter mean
(6.43), an unsupported "53 %" semantic comparison, a rep-3 cache claim that implied intervening
requests, an omitted first-run coding failure, a drafter description that did not match
`drafterWithheldReason: NotFasterOnThisMachine`, mixed 6.3/6.8 tok/s figures, "64 k" labels that were
39,368 actual tokens, a thermal confound in the MLX prefill baseline, and unit/range errors. All were
corrected; the cooled MLX prefill re-measurement (`ctxMlx-cool.log`) was added in response.

Codex CLI was unavailable for this review: the configured model `gpt-6.2-sol` is not in the
ChatGPT-account catalog (`model_not_found`). No paid API fallback was used.

## Appendix — reproduction

Scripts in `benchmarks/macbook-air-magnitude-20261209/scripts/`:

| file | purpose |
|---|---|
| `bench.py` | OpenAI `/chat/completions` harness: 5 semantic probes, executed coding test, JSON schema probe, 3 throughput reps with TTFT, context ladder, memory/swap sampling, optional sustained loop |
| `ctxonly.py` | context ladder only (32 k / 64 k), used after the main suite |
| `think.py` | `reasoning_effort` none/high probe with a fixed `max_tokens` |
| `sustained.py` | 600 s identical-request loop with RSS/swap samples |
| `run_tasks.sh` | three Hermes engineering runs against `/tmp/magqual-repo`, resets the fixture with `git checkout -- .` between runs |
| `restart_mlx.sh` | exact MLX restore command |

Commands (Mac, as `rosalandgroves`):

```sh
python3 bench.py --base http://127.0.0.1:10240/v1 --model keXjos/Qwen3.8-9B-mlx-4Bit \
  --label mlx-baseline-2 --out mlx-baseline-2.json --ctx 4096,8192,16384 --maxout 512
python3 bench.py --base http://127.0.0.1:10100/inference/v1 \
  --model hf:empero-ai/Qwen3.8-9B-Distill-GGUF/Qwen3.8-9B-Q4_K_M.gguf \
  --label mag-A-q4km --out mag-A.json --ctx 4096,8192,16384 --maxout 512 --reasoning none
python3 ctxonly.py http://127.0.0.1:10100/inference/v1 <model-id> 32768,65536
sh run_tasks.sh custom:magnitude "<model-id>" 3 mag
sh run_tasks.sh custom:mlx keXjos/Qwen3.8-9B-mlx-4Bit 3 mlx
```

Fixture for the engineering task: `/tmp/magqual-repo/stats.py` with `sum(xs) / (len(xs) + 1)` and two
`unittest` assertions (`mean([2,4,6]) == 4`, `mean([5]) == 5`). Accepted only if `python3 -m unittest -q`
exits 0 and `stats.py` differs from the commit.

Raw evidence: `raw/` — `mlx-baseline.json`, `mlx-baseline-2.json`, `mag-A.json`, `usage-{mag,mlx}-*.json`,
`magqual-runs-{mag,mlx}.txt`, `sustainedA.log`, `ctxA.log`, `ctxMlx64.log`, `showA.json`, `showB.json`,
`hw.json`.
