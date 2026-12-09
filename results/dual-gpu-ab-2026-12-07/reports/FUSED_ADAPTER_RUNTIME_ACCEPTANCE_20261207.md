# Runtime acceptance of the converted fused adapter — 2026-12-07 21:38

`models/loras/converted/qwen4-pi-hermes-concise-fused-qkvgate.gguf` (100,302,304 B, 440 tensors) is
loaded by the pinned engine `72a780e6a6b5e64aee96379f67765760003d7948` in an actual serving lane.

## Evidence

    unit        exp-exp-01-pi-fused-s0.5-18999.service   active
    argv        ... --lora-scaled .../qwen4-pi-hermes-concise-fused-qkvgate.gguf:0.5
    /health     200
    /props      model_alias exp-local, n_ctx 262144
    log         21:38:26 unit started; no adapter error; server reached healthy and served /props

llama-server exits on adapter load failure (it did so three times tonight on scalar/format errors), so
a healthy lane with the adapter in argv proves the loader accepted the file, resolved its targets, and
ran with it. Three earlier failures were all argument handling, not the adapter:

    21:33:37  --lora-scaled FNAME 0.5        "lora-scaled format: FNAME:SCALE"
    21:36:xx  both --lora and --lora-scaled  would have applied the adapter twice
    21:37:xx  stale transient unit           systemd-run refused, argv printed, no server error

## What this proves and what it does not

**Proved:** the fused `[attn_qkv | attn_gate]` file is structurally acceptable to the pinned loader at
a non-unit scale. The 60 targets that could not be applied from the raw adapter are now present in a
file the engine reads.

**Not proved:** that the fused row order is semantically correct. The loader accepting a tensor proves
shape and name compatibility, not that rows landed in the order the runtime expects. That claim needs a
behavioural comparison, and the clean one is:

    fused @ 1.0   vs   raw pi-v3 @ 1.0

Same underlying weights, different packaging (440 tensors vs 250). If the two agree on the suite, the
conversion is behaving; if fused diverges from raw by more than run-to-run noise, the row order is
wrong and the file must not be promoted regardless of how cleanly it loads.

## Scale caveat

This run is 0.5, and the raw adapter's measured effect at 1.0 is already the best efficiency result in
the campaign (14/24, 99.02 accepted/h, 67,025 reasoning tokens). Whether 0.5 preserves that or halves
it is the measurement in flight.
