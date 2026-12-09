# Host memory: what the swap actually is (2026-12-09)

The four-hour endurance interval swapped out ~41 GB and swapped back in ~24 GB, with swap-free
touching 1.8 GB. This records what that traffic is, measured after the interval, and separates three
things that were being read as one: an OOM kill, a memory leak, and anonymous page churn.

## 1. Nothing is leaking, and the OOM kill was a different process

    /proc/meminfo (idle)   MemTotal 64.4 GB   MemAvailable 36.5 GB   SwapTotal 67.1 GB   SwapFree 14.9 GB
    PSI memory             some avg10=0.03  full avg10=0.03
    PSI io                 some avg10=8.39  full avg10=8.23
    PSI cpu                some avg10=0.74

Memory pressure is zero at rest; **I/O is the stressed resource**, which is what swap churn looks like
from the scheduler's side. There is no leak: MemAvailable recovered to 36.5 GB once the interval ended.

The one kernel OOM kill in the window was **not** a lane:

    Dec 09 05:01:49 kernel: oom-kill:constraint=CONSTRAINT_MEMCG,
      oom_memcg=/user.slice/.../hermes-worker-proc_6ccdd93ca066.scope, task=python3, pid=1395107
      Memory cgroup out of memory: Killed process (python3) anon-rss:4131372kB oom_score_adj:200

That is a Hermes worker scope hashing ~41 GB of model artifacts with `oom_score_adj=200`. It was killed
by its **cgroup** limit with plenty of host memory free. Exit 137 here is an OOM, but of the worker
sandbox, not of the host — and the fix is that artifact hashing must not run inside a worker cgroup.

## 2. The swap is anonymous memory held by two long-lived servers

Snapshot during idle, after the interval:

| process | RSS | VmSwap | of which anonymous |
|---|---|---|---|
| basalt (pid 608847, `--spec 8`) | 9.5 GB | **32.0 GB** | 9.4 GB resident + 32.0 GB swapped, all anon |
| hindsight-extract (pid 8451, `-ngl 0`) | 3.3 GB | **10.5 GB** | anon |
| gpu1 lane (pid 1681734) | 1.3 GB | 0.2 GB | anon |

Two processes hold 42.5 GB of swapped-out **anonymous** memory between them. It is not page cache and
not the 41 GB BF16 engram mmap: `Pss_File` is 70 MB for basalt and 722 MB for hindsight-extract.
Basalt's `VSZ` is 276 GB, consistent with a very large KV/scratch reservation behind its 524,288-token
window.

## 3. The churn is those pages being faulted back in during inference

100 s of real Basalt load (two concurrent 1,200-token requests, guarded path):

    pswpin  +491,645 pages (~1.92 GB)      pswpout +0
    basalt VmSwap   31,230 MB -> 29,017 MB   (peak 31,230)
    hindsight VmSwap 10,260 MB -> 10,260 MB  (no change)
    gpu1 lane VmSwap    204 MB ->    204 MB  (no change)
    pgmajfault +104,269

One inference burst faulted **2.2 GB of Basalt's own swapped anon back into RAM**, produced zero new
swap-out, and touched neither other process. The interval's 41 GB out / 24 GB in is this mechanism at
scale: inference touches swapped pages, they return; under the interval's sustained pressure they are
evicted again. It is churn, not growth — and it is attributable to Basalt's anonymous reservation, not
to the engram and not to GPU1.

## 4. What follows

Ranked by expected effect, each requiring an authorised window:

1. **Shrink Basalt's context reservation** (524,288 -> 65,536 or 131,072). The 276 GB VSZ suggests the
   KV/scratch reservation is far larger than any task in the suite needs (the largest prompt measured
   4,880 tokens, the largest completion 16,306). This is the single biggest lever and it is currently
   *forbidden* by the directive's "preserve accepted context configuration" — it needs an explicit
   owner decision and a paired re-qualification.
2. **`MemorySwapMax=0` on `basalt-gpu0`** so its ~10-12 GB of anon stays resident instead of letting
   32 GB sit in swap to be re-faulted. Reversible; needs owner approval because basalt-gpu0 is a
   protected service. Do not read this as "disable swap": the host keeps swap for everything else.
3. **Move artifact hashing out of worker cgroups** (the 05:01 OOM). Cheap, uncontroversial, immediate.
4. **Hindsight's 10.5 GB anon swap** is a second instance of the same pattern in a `-ngl 0` server;
   shrinking its context has the same effect at smaller scale.

Explicitly **not** recommended: Q8 engram for memory reasons (measured: PSS +0.36 %, swap-in
identical, only storage reads improve), raising overcommit, or disabling swap host-wide.

## 4a. It happened for real: the lane stalled on swap and stopped its engine

At 10:33 UTC, while a Kanban worker was using the lane through the guard, Basalt stopped its engine:

    [server] error: engine reported request exceeds the context window ...
    basalt serve: error: no progress for 60 s during a request (request -1) - stopping the engine
    threads waiting on the disk (state D): 1 of 292 - the engine is waiting for the drive
    memory: 9498 MiB resident, 31653 MiB in swap, 32209 MiB RAM available; 2123616 major page faults

That is the predicted failure mode, observed: 31.6 GB of the engine's own memory in swap, a request
that faulted it back in, a 60-second window with no progress, and the engine killed by its own stall
detector. The server restarted it on the next request (569 tok/s, 12/16 drafts accepted), so the lane
recovered without intervention — but any request in that window fails.

This moves §4 item 1 and 2 from "worth doing" to "required before the lane is called production
ready": the context reservation is why 32 GB is swappable in the first place, and `MemorySwapMax=0`
would have kept it resident (32 GB available at the time of the stall). Neither was applied: both need
an authorised window, and forcing 32 GB resident without one risks the OOM this is meant to prevent.

## 5. GPU headroom

VRAM during the interval peaked at 25,864 MiB; at rest GPU0 is 25,644 MiB and GPU1 24,934 MiB of
32 GB, leaving ~6.4 GiB and ~7.1 GiB — above the 4 GiB target on both lanes.
