# 256K fixed expert-cache qualification

The 36 GiB candidate passed the functional replay. The working profiles use
24 GiB. In one replay the larger cache improved prefill by 2.9% and used about
12 GiB more VRAM across the two GPUs. OS and storage cache state and ambient
I/O were uncontrolled.

| Measurement | 24 GiB baseline | 36 GiB candidate |
|---|---:|---:|
| Configured context | 262,144 | 262,144 |
| Prompt tokens processed | 261,121 | 261,121 |
| Prompt-cache tokens reused | 0 | 0 |
| Returned total / delta | 1244 / 330 | 1244 / 330 |
| Near-full request seconds | 2,744.25 | 2,667.84 |
| Prefill tokens/s | 95.21 | 97.93 |
| Engine arena hit rate | 39.8% | 40.5% |
| Arena unplaced / failed reads | 0 / 0 | 0 / 0 |
| Peak VRAM used, GPU0 / GPU1, MiB | 18,647 / 17,093 | 24,790 / 23,206 |

Both arms used the same prompt bytes, engine build and model path. The expert
cache budget was the sole engine argument change. The pinned Tandem v0.5.2
engine used original checkpoint weights, a 1:1 layer split, FP16 K/V, logical
batch 512, physical batch 128 and zero RAM expert cache. Speculation was
disabled and `LLAMA_MOE_TAIL_SKIP=0` disabled the optional approximate mode.

With 36 GiB, estimated minimum sampled CUDA-usable VRAM headroom was 7,320
MiB on GPU0 and 8,904 MiB on GPU1, above 6 GiB on each. One-second sampling
can miss transients. The two decode samples were only 11 tokens each.

The independent read-only review checked prompt identity, launch arguments,
measurement confounders and the fidelity criteria. The pinned engine lacks
routed-versus-executed expert counters. The observed checks establish exact
retrieval and zero reported arena allocation failures for this workload.
Per-token expert execution equality remains unproven.

The earlier interrupted attempt stopped at 28,672 tokens and has no completed
result. The completed replay and comparison are recorded in
`evidence/cache-comparison-20261130.json` and
`evidence/cache36-replay-20261130/`. The verified 24 GiB context ladder is
preserved separately.
