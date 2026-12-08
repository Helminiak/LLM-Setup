# Why the fused attn_qkv_gate layout is [qkv | gate] — three independent citations

Independent review (Codex round 5) correctly refused to accept a call-site comment as proof of
stored row order, and asked for a converter write path or a consumer that slices the rows. The
consumer is the stronger evidence, and it exists:

    src/models/qwen4exp.cpp:687-695

        if (model.layers[il].wqkv_z) {
            // qkv and z read the same input: one matmul, then the qkv rows and the z rows
            ggml_tensor * qkvz = build_lora_mm(model.layers[il].wqkv_z, input);
            const int64_t n_qkv = qkvz->ne[0] - n_z;
            ggml_tensor * qkv_mixed = ggml_view_3d(ctx0, qkvz, n_qkv, ... offset 0);

The projection is executed once and the rows are read as `[0, ne0 - n_z)` = qkv, with the trailing
`n_z` rows = z (the gate). That is a leading-block split, so the stored order is qkv first, gate
last. An interleaved or reversed layout would have to slice with a stride or a non-zero offset and
does not.

Two supporting citations, in the order they were found:

1. `src/models/qwen4exp.cpp:240` — "matmuls that read the same input: try the merged **[a | b]**
   weight the converter writes", i.e. the merged tensor is defined as a's rows then b's.
2. `src/models/qwen4exp.cpp:250` — the merged tensor is created as `{n_in, n_a + n_b}`, and at
   `:281` the call passes ATTN_QKV (8192 = key_dim*2 + value_dim) as a and ATTN_GATE
   (4096 = value_dim) as b, giving the base's observed `[2048, 12288]`.

The adapter's own split corroborates it: its `attn_qkv` lora_b has 8192 rows and its `attn_gate`
lora_b has 4096, summing to the fused 12288.

## What this does and does not prove

Proves: the row order the runtime expects is qkv-then-gate, so `B' = blockdiag(B_qkv, B_gate)` and
`A' = vstack(A_qkv, A_gate)` reproduce the two deltas in the positions the runtime reads.

Does not prove: that the pinned `build-sm120` loader accepts a mixed-rank adapter file, or that it
applies LoRA to a tensor reached through this merged path at runtime. Both need an idle lane; the
first is the admission test.

Note also that `create_merged` is optional in the model loader — `qwen4exp.cpp:250-254` tries the
merged tensor and falls back to the separate `attn_qkv` and `attn_gate` tensors when it is absent.
So a base carrying the *unfused* pair would accept the original adapter unchanged; our base carries
the merged one, which is why conversion was needed for the older file at all.
