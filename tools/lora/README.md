# LoRA fusion verification

`test_fused_equivalence.py` verifies, from the two GGUF files alone, that a
`qwen4exp` LoRA adapter rewritten into the fused `qkv_gate` layout is the
mathematically correct conversion — and refuses to pass if it is not.

    PYTHONPATH=/home/joe/src/llama-gyro-main/gguf-py python3 tools/lora/test_fused_equivalence.py

It recomputes every destination block from the source factors with its own arithmetic
(no reuse of the conversion script's helpers), checks row placement, per-module scale
folding (rank 32/64 against alpha 64), grouped-head ordering and SSM layout, and then
runs 14 negative controls which must FAIL: q/k swap, alpha=rank for rank-32 modules,
transposed factors, head-group permutation, deinterleaved full-attention q/gate.

Evidence for the 2026-12-08 run: `EVIDENCE-fused-equivalence-20261208.log`
(250 modules bit-exact, max_abs 0.000e+00; 60 fused modules with src scale 2.0 folded to 1.0;
all negative controls failed as required; 7 tests OK in 48.6 s).
