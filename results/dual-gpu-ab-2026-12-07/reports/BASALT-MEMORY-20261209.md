# Basalt host memory: allocation, stall, and the swap-isolation qualification

GPU0 (Basalt NVFP4, Qwen4-35B-A3B) stalled its **engine** four times — 2026-12-08 15:49, 18:54, 21:19
and 2026-12-09 10:33 — while its systemd service never restarted (`NRestarts=0`). Each stall was
`no progress for 60 s during a request`, and the engine killed itself so the server could start it
again. This records what the memory actually is, what the stall actually was, and what was qualified.

## 1. Configuration under test

    models[0]: alias qwen4-35b-a3b, kv int8, max-context 524288, max-running 24, vision dynamic
    engine:    spec 8, prefill auto, ple-io direct, ple-row-cache 0, prompt-cache 24,
               checkpoint-pool-mib 4096, vram-reserve-mib 1024, conversation-cache-mib 8192,
               conversation-cache-slots 8, conversation-cache-min-free-mib 8192,
               resident-budget-gib 4, ram-reserve-mib 1024

## 2. Context is not the memory. The host caches are.

Three measurements on the same host, same model, same effort/budget/sampling, each after a clean engine
start plus one 1,645-token / 10,818-token request:

| # | max-context | conversation cache | checkpoint pool | RSS | Anonymous | Swap |
|---|---|---|---|---|---|---|
| A | 524,288 (5.5 h uptime) | 8192 MiB / 8 | 4096 MiB | **12.75 GB** | 10.70 GB | 0 |
| B | **131,072** | 8192 MiB / 8 | 4096 MiB | **12.61 GB** | 10.54 GB | 0 |
| C | 131,072 | **2048 MiB / 4** | **1024 MiB** | **9.50 GB** | 7.44 GB | 0 |

A 4x reduction of the context window saved **0.14 GB (1 %)**. Cutting the two host-side cache budgets
saved **3.11 GB (24 %)** — and even that is less than the 9 GiB removed, because the caches are
*budgets that fill with use*, not reservations.

The 12.7 GB breaks down as the engine's own accounting: conversation cache (8 GiB budget) + checkpoint
pool (4 GiB) + ram-reserve (1 GiB), with 1.77 GB of shmem and only 251 MB of file-backed PSS. The
largest anonymous mappings are 4.19 GB, the heap at 1.37 GB, and two `/dev/zero` staging segments of
885 MB and 528 MB. **No CUDA pinned allocation appears in the top mappings**, and `Pss_File` is 251 MB,
so nothing here is a hidden file cache.

The 32 GB of *swapped* anon seen in the 12 h 52 m instance therefore was not 524288-token KV sitting
preallocated. It is what those same structures become after a day of real traffic: the conversation
cache fills toward its 8 GiB budget, the checkpoint pool toward 4 GiB, and int8 KV grows with the
context actually used — including the request recorded in the stall report as
`reading the prompt, from token 171058`, a 171k-token prompt that a 524288 window permits.

## 3. What the stall actually was

Each stall report names the same stage and the same blocker:

    stage "request -1" (x3), "batch window -1" (x1), "reading the prompt, from token 171058" (x1)
    no progress for 60 s during a request - stopping the engine so the server starts it again
    threads waiting on the disk (state D): 1 of 292 (folio_wait_bit_common x1)
      the engine is waiting for the drive ... with --ple-io direct (--ple-io ram)

So two mechanisms, and they are distinguishable:

1. **Page-in stalls under memory pressure** (the 10:33 event): 31.98 GB of the engine's anon was in
   swap, a request faulted 1.92 GB back in, 2.12 M major faults accumulated, and one 60 s window had
   no progress.
2. **Direct-I/O stalls on very large prompts**: `ple-io direct` bypasses the page cache, so PLE/engram
   reads go to NVMe on demand; a 171k-token prompt turns that into sustained reads that can exceed the
   same 60 s watchdog.

Neither is fixed by adding swap, and neither is fixed by restarting on a schedule.

## 4. What was qualified

**Context 131,072 is kept.** It costs ~1 % RSS at idle but it bounds the worst case: a 171k-token prompt
is now refused instead of allocating 171k of KV and driving minutes of direct reads. It also matches the
established engineering requirement (~128K).

**`MemorySwapMax=0` on `basalt-gpu0` — PASS.** Applied as a drop-in
(`~/.config/systemd/user/basalt-gpu0.service.d/20-memoryswap.conf`); host swap, systemd-oomd and every
other unit untouched; rollback is deleting the file. Verified `memory.swap.max=0` in the cgroup, then
240 s of sustained load, three concurrent workers through the production path `:19097`:

    requests        27 (9 per worker)          errors          0
    latency         p50 ~27 s, 20-32 s         stalls          0
    peak RSS        10.46 GB (idle 9.50)       peak anon       8.00 GB
    VmSwap          [0] in every sample        swap-out        0 MB
    swap-in         8 MB (one page)            memory PSI      0.00

Then the accepted cache budgets were restored (8192/4096/8) with the same context and swap isolation,
and the same three-worker load was replayed to decide whether the 3 GB saving is worth its prompt-cache
cost:

| caches | window | requests | errors | latency | swap-out | swap-in |
|---|---|---|---|---|---|---|
| 2048/1024/4 | 240 s | 27 (9/9/9) | 0 | p50 27 s, 20-32 s | 0 MB | 8 MB |
| 8192/4096/8 (accepted) | 180 s | 22 (8/7/7) | 0 | p50 28.7 s, p95 33.3 s | 0 MB | 2 MB |

Throughput 0.113 vs 0.122 requests/s, i.e. the accepted caches are ~8 % faster under identical load while
costing 3 GB — and 3 GB is not scarce on this host (34 GB available, swap banned for the cgroup, anon
capped at 18 GiB soft). So the caches stay as accepted, and the memory envelope does the protecting.

**No stall occurred after 10:33**, across every restart, both memory configurations and both load runs.

## 5. Independent challenge, and what it changed

Claude reviewed this independently (`reviews/claude-basalt-memory-20261209.md`) and rejected
`MemorySwapMax=0` as a first move: it "converts slow page-in into an OOM kill", does not free pages
already swapped, shifts reclaim onto the other lane, and "fixes nothing: the unbounded consumer
remains". Its arithmetic: the configured caps (4+8+4+1 GiB) sum to 17 GiB while the long run held
~41 GB, so **at least ~20 GB came from a consumer that is not in the settings list** — its top suspect
being `prompt-cache: 24`, which is capped by *entry count*, not bytes.

Two of its predictions were tested immediately:

- **The checkpoint pool is a reservation, not a budget.** Its strongest evidence was the mapping size
  (4,194,304 kB = exactly 4 GiB). My A/B agrees: cutting the pool 4096→1024 MiB removed 3.11 GB of RSS,
  i.e. very close to the 3 GiB removed. The conversation cache, by contrast, saved almost nothing
  (8 GiB → 2 GiB changed RSS by ~0), so it is lazy.
- **`prompt-cache` 24 → 4 at startup changed nothing** (12.602 GB with 24, 12.601 GB with 4), which
  falsifies the eager version of the hypothesis but not the growth version: like the conversation cache
  it can only fill with use, so it needs the slope measurement rather than a restart.

**What was adopted from the challenge:** a soft backstop next to the swap ban —
`MemoryHigh=18G` — so an anonymous rise is throttled and reclaimed *before* it can reach an OOM under a
no-swap cgroup. The envelope is now: 18 GiB soft (throttle), 48 GiB hard (OOM), 0 swap, against a
measured 12.6 GB resident.

**What was rejected:** cutting `prompt-cache` or the conversation cache permanently on the strength of a
startup measurement. Neither showed a benefit, both cost prompt reuse (and therefore re-prefill, which
hits the same NVMe the stalls come from). They stay at their accepted values until a slope measurement
justifies changing them.

**What must still be measured (Claude's S0/S1):** the anonymous-memory slope over hours, per-cgroup
`memory.pressure`, second-lane and Hindsight peak RSS, minimum MemAvailable under both lanes, and whether
swap shares the NVMe with the PLE files. Until that slope is known, the honest statement is that the
failure is **bounded and instrumented**, not that its root cause is fixed.

## 6. What remains open

- `ple-io direct` is still the right explanation for mechanism 2. `ple-io ram` would trade RAM for NVMe
  latency and is untested; with 34 GB available it is affordable, but it also re-introduces page cache
  pressure, so it needs its own A/B rather than a swap of one number.
- The 60 s watchdog is a symptom detector, not a fix. Raising `--stall-seconds` would hide both
  mechanisms and is explicitly not proposed.
- Sustained multi-turn cache hit rates were not measured, which is the cost side of any cache reduction.
