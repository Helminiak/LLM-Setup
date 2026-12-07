# Dual-RTX-5090 real-world A/B — interim evidence record (2026-12-07)

Status: **IN PROGRESS** — 4.5-hour concurrent endurance soak running; this file is committed
early so the measured findings survive a session failure. Final record replaces the IN PROGRESS
sections after the soak completes.

Everything below is measured on this host. Nothing is inferred from a model card, a config file
or a prior report.

## 1. The two configurations actually loaded

Neither identity was assumed. Both were read from the live process command line, `/props` and
`systemctl --user show`.

| | **A** | **B** |
|---|---|---|
| alias | `qwen4-iq4xs-q8engram-gpu0-qualification` | `gsq-iq3s-candidate` |
| model | `Qwen4-35B-A3B-UD-IQ4_XS` | `Qwen4-35B-A3B-GSQ-RCO-IQ3_S` |
| engram (`--ple`) | `UD-Q8_K_XL` shard 2 | `ngram-BF16` (40.96 GB) |
| mmproj | F16 | BF16 |
| ctx | 131,072 | 262,144 |
| KV | f16/f16, flash-attn on | f16/f16, flash-attn on |
| batching | 2048 / 512 | 2048 / 512 |
| speculation | none | MTP depth 2 |
| reasoning arg | `high` | `xhigh` |
| offload | `-ot per_layer_token_embd=CPU` | none |
| runtime | `b1-72a780e` | `b1-72a780e` |
| GPU | 0 (PCIe Gen5 **x8**) | 1 (PCIe Gen5 **x4**) |
| systemd unit | `qwen4-lane-gpu0.service` | `gsq-iq3s-262144.service` |
| artifact storage | SATA `/mnt/llm` | NVMe `/home/joe/models` |

Full record including byte sizes, cgroup limits and effective template parameters:
`baseline_manifest.json`.

Template as reported by `/props`: `chat_format=Content-only`, `reasoning_format=none`, yet
`reasoning_content` **is** populated on the wire. Both lanes behave identically here.

## 2. Defect found in the as-loaded state (fixed)

GPU0's server had been launched at 22:47 by a Hermes Kanban worker and therefore inherited that
worker's **4 GiB cgroup**:

```
memory.max            4294967296
memory.peak           4295016448
memory.events max     184791        # sustained reclaim pressure
MemorySwapCurrent     6147694592
```

This is the defect the 01:42Z checkpoint flagged as still open on the production lane. It was
reproduced live and corrected by moving the identical argument vector onto the installed
`qwen4-lane-gpu0.service` (`memory.max = max`).

**Honest result: no throughput regression was demonstrated from the cap.**
Single-variable test, same request both sides:

| condition | prefill tok/s | decode tok/s | note |
|---|---:|---:|---|
| capped 4 GiB | 8,341 | 186.1 | 517 completion tokens, natural stop |
| uncapped | 6,478 | 189.2 | 3,094 completion tokens, natural stop |

The prefill dip is cold page cache after the reload, not the cap. What the cap demonstrably cost
was **host swap**: releasing it dropped swap use 21.08 → 17.1 GB. Recorded as an environment
correction, not as a performance win.

## 3. Frozen 17-case suite A/B (concurrent, both lanes)

Suite `suite_v2.json` sha256 `9c77afb8…` — verified equal to the hash in the existing ledger.
Budget: per-case declared `max_tokens`, else **16384**. `reasoning_effort=xhigh`,
`preserve_thinking=true`. No reasoning cap was observed: the longest single response was 11,309
completion tokens with `finish=stop`.

| | A (IQ4_XS) | B (GSQ IQ3_S) |
|---|---:|---:|
| deterministic cases | **15/16** | **16/16** |
| completion tokens | 38,366 | 34,285 |
| wall (concurrent) | 230.4 s | 189.2 s |
| tokens per accepted case | 2,558 | 2,143 |
| truncations | 0 | 0 |
| tool-call case | pass | pass |
| vision case | pass | pass |
| 123K retrieval (3 needles) | 3/3 | 3/3 |
| 123K 5-needle | 5/5 | 5/5 |

## 4. The prior verdict was wrong, and this is the correction

The existing record (issue #36, comment 7474675066) attributed GSQ's 16/17 to a
"`COUNT` derived-field handling" regression and treated it as candidate-specific. Re-running
shows the reverse and shows the case is flaky on **both** models:

| observation | A (IQ4_XS) | B (GSQ) |
|---|---|---|
| this A/B | 9/10 **fail** | 10/10 |
| h1 repeats | 10/10, 10/10, 10/10, **7/10** | 10/10 ×5 |
| crossover run | 9/10 (GPU0) | 10/10 (GPU1) |
| prior record | 10/10 | 9/10 **fail** |
| pooled | 46/50 (92 %) | 69/70 (98.6 %) |

The A failure mode is specific and reproducible: `KeyError: ''` — the empty/default section name
in the ledger spec is not initialized. The 7/10 sample failed four assertions on that branch.
`h1_ledger_parse` is therefore a **shared stochastic boundary at T=1.0**, and a single paired run
cannot rank the models on it.

## 5. GPU crossover — PCIe is not the confounder

Both configs were reloaded onto the opposite GPU (20 s) and re-run on the same 15-case subset.

| condition | decode median tok/s | prefill median tok/s |
|---|---:|---:|
| A on GPU0 (x8) native | 194.7 | 1,227 |
| A on GPU1 (x4) cross | 193.0 | 1,170 |
| B on GPU1 (x4) native | 228.6 | 1,229 |
| B on GPU0 (x8) cross | 230.5 | 1,262 |

- Same model across links: A −0.9 % decode, B +0.8 %. **Gen5 x8 vs x4 has no measurable effect**
  on steady-state decode or prefill for a fully VRAM-resident model.
- Same GPU across models: **B is +18.4 % decode on both GPUs** — identical on x8 and x4, so the
  difference is model/speculation-attributable, not GPU-attributable.

An unresolved point is stated rather than papered over: in the two concurrent runs, the lane on
GPU0 recorded a failure both times (A: h1; B: c4_merge_intervals) and the lane on GPU1 passed
both times. With n=1 per cell that is not attributable — the endurance soak exists to settle it.

## 6. Reproduce

```
configs/lane-A.sh 0 18997            # Model A on GPU0
configs/lane-B.sh 1 18999 262144     # Model B on GPU1 with MTP depth 2
runners/suite_runner.py --port 18997 --model qwen4-iq4xs-q8engram-gpu0-qualification \
    --label A --out ab_A.jsonl
runners/rw_runner.py --port 18997 --model qwen4-iq4xs-q8engram-gpu0-qualification \
    --label A-rw --out rw_A.jsonl
```

`configs/lane-A.sh` / `configs/lane-B.sh` take `(cuda_device, port)` and reproduce the exact
launch. The prior `lane-gpu0-ROLLBACK.sh` in `qwen4-p0-20261206/converter/` is **misnamed** — its
contents are the GPU1 script; `lane-gpu0-incumbent.sh` beside it is the correct GPU0 launcher.

## 7. Not yet established

- Endurance: ≥4 h concurrent, ≥20 graded tasks and ≥100 requests per lane, telemetry ≤5 min,
  pinned restart ≤60 s, VRAM/swap drift windows. **Running.**
- Re-verification of model artifact sha256 (deferred so the hashing I/O does not pollute the
  endurance I/O measurements).
- Real-world Flow42/NinjaScript task block (fixture frozen at sha256 `afef6b76…`, 9 tasks /
  31 assertions, all proven satisfiable by reference implementations).
