# Ledger correction — 2026-12-07 22:15 ET

Owner directive §2. Historical evidence is retained; the *claims* are corrected here. Where a number
stands, it stands with a narrower meaning than I gave it.

## 1. Withdrawn: "the noise floor is established"

I wrote that baseline reproducing 12/24 twice "establishes the noise floor". That is wrong twice over.

- The 20:54 pair is contaminated and already withdrawn. It cannot support anything.
- Even the clean pair is not independent confirmation. The suite is **six** tasks; n=24 is four
  executions of each. Reproducing 12/24 means the same six items behaved the same way twice, not that
  the measurement is stable over engineering work. Between repeats, per-task results moved by
  ±1–2 of 4 while the total held — that is composition, not precision.

Correct statement: **the aggregate total on this six-task suite repeated once. That is not a noise
floor for model capability and must not be used as one.**

## 2. Qualified: accepted-per-hour and tokens-per-accepted

Both depend on the grader being right, and this session found the grader's *harness* wrong once
(shared grading directories). They are honest only to the extent the acceptance is. Token totals are
directly measured and carry no such dependency; where the two disagree, trust the tokens.

## 3. Corrected: Q8 engram does not reduce GPU VRAM

I implied a VRAM headroom benefit. Measured, in campaign lanes on both GPUs during baseline and Q8
arms: **~25,100 MiB resident in both cases** (25,112–25,140 MiB). The engram is 21.76 GB Q8 versus
40.96 GB BF16, which reduces host-mapped storage and the potential resident footprint — it does not by
itself move weights off the GPU. Any VRAM claim needs a measurement showing VRAM actually fell, and
none exists.

## 4. Narrowed: Pi-Agent v3

Established: at equal accepted count on the six-task suite, 36% fewer reasoning tokens, 45% fewer
tokens per accepted task, 34% more accepted tasks per hour. That is real and directly measured.

Not established: equivalent hard-task engineering capability. `eng06-analyser` — the only task in the
suite drawn from real repo code with a full hidden acceptance suite — went 2/4 baseline to 0/4 with the
adapter. On a 12-sample comparison that is not significant, and it is also not nothing. The correct
summary is "promising efficiency improvement, hard-task capability unresolved", which is what the
owner said and what the data supports.

## 5. Corrected: the fused adapter is not shown correct

I recorded "first runtime acceptance of the fusion by the pinned loader". That is all it is: the
loader accepted shapes and names and served at 191 t/s. It says nothing about whether the stored row
order matches what the runtime expects. Loader acceptance and behavioural similarity are both
insufficient.

Required before the fused file is promoted:
- numerical delta: per-tensor comparison of the fused `attn_qkv` rows against the raw adapter's
  `attn_qkv` and `attn_gate` applied separately, at the same scale, on the same inputs;
- layout validation: a test that distinguishes row order from row content — permuting rows must fail it.

Until both exist, `qwen4-pi-hermes-concise-fused-qkvgate.gguf` is an *experimental artifact* and its
results are not attributable to "Pi/Hermes concise".

## 6. Standing numbers, with their real scope

| arm | n | accepted | reasoning tok | note |
|---|---|---|---|---|
| baseline xhigh | 24 | 12 | 105,009 | six tasks × 4 |
| pi-v3 s1.0 | 24 | 14 | 67,025 | efficiency gain; eng06 lost |
| Q8 engram | 24 | 13 | 104,028 | no VRAM change measured |
| KVLink s1.0 | 24 | 14 | 118,999 | 8 truncations, 2× median latency |
| fused s0.5 | 24 | 15 | 84,759 | experimental artifact, not evaluable as "Pi" |
| low effort | 24 | 9 | 27,844 | 135.5/h but loses eng06 and exactness |
| high effort | 24 | 11 | 79,347 | 6 truncations; between low and xhigh |

All of these are six tasks. None of them is a measurement of engineering productivity.
