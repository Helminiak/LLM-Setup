# Endurance verdict — 2026-12-09T16:27:54Z → 20:27:54Z (window 2)

**Verdict: ACCEPTED.** Machine-checkable record:
`endurance-production/POSTRUN-ACCEPTANCE-20261209T152929.json`, produced by `postrun_acceptance.py` with
exit 0 and `{"verdict": "ACCEPTED", "problems": []}`.

## 1. Interval

| | |
|---|---|
| declared | 2026-12-09T16:27 → 20:27 |
| observed | 4.001 h (journal span 1796833674.06 → 1796848077.43) |
| records | 8,275 |
| graded requests | 59 (eng05-fix 10, eng05-fresh 10, eng06-analyser 10, num-half-even 10, serialize-contract 10, longctx-retrieval 9) |
| failures | 0 |
| engine pid changes | 0 |
| dead threads | 0 |
| guard rejections | 0 |
| guard count failures | 0 |

Both lanes served continuously and were still `SERVING` when acceptance ran.

## 2. Engineering acceptance — attributed to the lane that produced it

    gpu0-basalt  :19097   24 / 30 graded accepted (80 %)   4,188 load requests
    gpu1         :19098   18 / 29 graded accepted (62 %)   3,495 load requests

Per workload, both lanes, from the journal:

    workload             gpu0        gpu1
    eng05-fix            3/3         3/3
    eng05-fresh          1/3         1/2
    eng06-analyser       2/2         0/2
    longctx-retrieval    2/2         2/2
    num-half-even         0/2         0/2
    serialize-contract   2/2         2/2

`num-half-even` is rejected on both lanes, and `eng06-analyser` splits by lane. Both reproduce findings from
earlier windows rather than restating them: `num-half-even` scored 3/4 in one overnight arm and 0/5 in
another under a frozen configuration, so its grade is not a stable discriminator and it is the largest single
contributor to the acceptance gap here. Every rejection in this window is `finish=stop` with no transport
error and no grader error, i.e. a genuine model answer the grader refused — infrastructure failures were never
counted as rejections.

## 3. Anonymous-memory slope and cgroup pressure

Measured over the **final 2.2 h only** (264 samples, `memory-timeseries.jsonl`). The collector was restarted
after the smaps parser fix, so the first 1.8 h of the window has no memory series — this is stated rather
than papered over.

    anon slope        +32.8 MB/h   (11,382 → 11,626 MB over 2.2 h, +244 MB total)
    rss slope         +31.9 MB/h
    verdict           settling (last-hour slope < 25 % of first-hour slope)
    engine cgroup     memory.swap.max=0, swap used 0 MB throughout
    memory.events     high 0, max 0, oom 0, oom_kill 0
    PSI memory        +0.2 s of "some" total across 2.2 h (avg10 0.02 at the end)
    PSI io            +57 s "some" total — I/O pressure present, memory stalls absent
    host MemAvailable +2,680 MB (23,817 → 26,497 MB): the host had MORE free memory at the end
    host swap used    18,835 → 19,264 MB (+429 MB, host-wide, not attributable to Basalt)

At 32.8 MB/h the engine reaches ~1.6 GB of additional anon over 48 h, well inside the 18 GB `MemoryHigh`
backstop and nowhere near the 48 GiB `MemoryMax`. The failure mode this was built to prevent — 31.98 GB of
swapped anon and 2.12 M major faults under load — did not recur: cgroup swap stayed at exactly zero and
`high_events` never incremented, so the soft backpressure was never even needed.

## 4. Exact configuration fingerprints

    basalt config     185e6d01db60a3d51532bfe30a168caea33d8b23ab6d939db615f9ac2c54a9d0
    endurance manifest 78642919e96c80734034605b4a164448d603703da09193970f09dcd3d47ac3c1
    guard (both lanes) bd74a6c7defe677842cdee83b85256eca0edeca8c3a5766ef780467c442d5eb6
    engine            3c95726a… (build-sm120/bin/llama-server)
    model (GPU1 base) 8f6eca998b30c253110c9916abcdc6d3ce659e771036feed1d918c92e92beb6e
    engram BF16       7acac59cc1bc60d702b85cb99bee81f9912a011b91e6051f836af5d45f70ad49
    mmproj            93d26db1c905ea7fe0635cd85ff7622c477b94dc5d6fbe3f9926a14ad123d69a

Basalt runtime: max-context 131072, kv int8, spec 8, prefill auto, ple-io direct, ple-row-cache 0,
prompt-cache 4, checkpoint-pool 1024 MiB, conversation-cache 2048 MiB / 4 slots, resident-budget 4 GiB,
`MemoryHigh=18G`, `MemoryMax=48G`, `MemorySwapMax=0`, `NRestarts=0`.

## 5. Attribution — what this does and does not qualify

**It qualifies BASE-GSQ-001.** The GPU1 lane ran the *unpatched* foundation `8f6eca99…` with the Pi-Agent v3
LoRA at scale 1.0, guarded on :19098, for the whole interval; the acceptance record verifies that model file
by sha. `configs/baselines/ACTIVE` remains `BASE-GSQ-001`.

**It cannot qualify BASE-GSQ-002.** The patched foundation `4177fa74…` was never loaded in this window. No
result here — not the acceptance rate, not the memory slope, not the zero-failure record — transfers to the
patched candidate. BASE-GSQ-002 stays `0.1.0-proposed` with `"production_acceptance": "NOT GRANTED"` until it
runs its own interval through the guarded path on the patched artifact.

**It does not establish 48 h stability.** Four hours at 32.8 MB/h is a slope, not a projection with evidence;
the 48 h observation starts after authorized production integration and is a separate record.

**It does not validate exact prompt counting on GPU0.** Every GPU0 request in this window was counted
approximately, because Basalt has no `/input_tokens` and the guard was frozen. Exact counting is built and
verified (`exact_count.py`, 542 == 542 on a tool-heavy conversation) but not wired in.
