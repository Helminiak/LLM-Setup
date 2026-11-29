# Targeted compatibility alternative review

2026-11-29; read-only source/API follow-up. No engine build or inference.

## Actual local checkpoint gate supplied by P00/P03

Supervisor evidence `/home/joe/.local/state/strata-5090fe/20261129/compatibility.json`: qwen4exp.block_count=49, nextn_predict_layers=1, expert_count=256, expert_used_count=10, indexer.top_k=2048. Strict converter checks 1,256 tensors and rejects nine, all in embedded blk.48 MTP: Q5_K or Q8_0 hyper-connection projections/injections, router, indexer q/k projections requiring BF16. Zero lossy conversion records; one exact widening. No pack created. Therefore generic warning about PLE F32 narrowing is not an actual additional failure for this checkpoint; existing compiled QSA budget matches2048 and is not an actual discrepancy.

## Strongest relevant unmerged alternative: PR6433

https://github.com/Niko1221/Strata/pull/6433 — head84376bd1581d14632538f6065764d57ecc95b92c, `ByteJuggler/Strata`, branch `pr/engine-mtp-expert-count`.

The PR explicitly fixes256-expert MTP and adds `terminal/tools/mtp_from_gguf.py`. It was tested on a pruned Q4_K_M derivative on Windows3090/6900XT. This is relevant evidence, but **does not clear this mission's exact checkpoint gate**:

- `restore()` requires exactly ONE blk block in the input. The untouched combined49-block checkpoint is refused. It cannot directly use this file, even with native MTP disabled.
- `load()` accepts BF16/F32 tensors only; Q5_K/Q8_0 raise ValueError `only BF16/F32 files can be restored exactly`. The nine offending MTP tensors therefore remain unsupported. Quantized MTP experts also fail this helper, even though native expert layouts exist elsewhere.
- `as_bf16()` rounds F32 to BF16. For norms it subtracts1 before rounding; PR reports29/31 original BF16 tensors byte-identical but two norms differ (one of10,240 values about3e-8). That is explicitly not a universal tensor identity proof.
- The suggested pipeline then uses mtp_pack.py, which quantizes BF16 routed experts to chosen q2_0/q4_0/iq4_nl/q8_0; mtp_rt.py quantizes large BF16 dense projections toQ8_0. The PR's byte-identical claim is about its512-expert output versus the old tool, not preservation of this custom checkpoint's original Q4_K_M tensors.
- Engine patch only adjusts `draft_geometry.n_expert` by experts.bin size. It does not change qwen4exp runtime block_count49→48 geometry, support embedded nextn, read custom3step metadata, or change per-stream normalization. `--mtp-hnorm stream` already exists independently; it is not proof equivalent to custom STEPS_3.
- PR file list is only generate.cpp, mtp_rt.py, mtp_from_gguf.py, test_mtp_from_gguf.py. No native small-quant loader/kernel changes or lossless embedded-MTP integration.

Disposition: **UNSUITABLE for this exact checkpoint under present constraints**. No reason to compile/apply it just to produce a benchmark. No arbitrary conversion, tensor omission, stock-MTP substitution or original-header editing is authorized by successful source inspection.

## Published baseline verified against same blockers

Resolved published build id to full source SHA `a5bfe0369bfb9471fc72a7124910db93e40fd960`. Retrieved four source files from that exact commit. All are byte-identical to main8db8753d55850a1e36cf61db19faf8f08fa90f30:

- engine/include/strata/core/family_layout.hpp: SHA2560a7689484f35616538ff191c11ddb4e786c3df2b5f422ebff713d7bcdf79139d.
- terminal/tools/iq_pack.py: SHA25695e04b4a1f6a16e4ad5d1f13b4ecad0005a4fd22e9fc9a357fe1666922b8950d.
- terminal/tools/mtp_rt.py: SHA25605cdccea28dde548cdbd2758c50050e5046d0b76773bc6ec404a8f985130d7ea.
- engine/include/strata/core/geometry.hpp: SHA256175775db467519ede2abf16deb923922264b85d1824631f4229ced24b33eff93.

Thus the observed strict converter rejects apply to both published and main source. Both read qwen4exp block_count49 as49trunk layers (only qwen35moe subtracts nextn); compiled Flash-Next is48. Disabling MTP does not change the geometry read. Altering geometry to discard embedded blk48 would need explicit documented implementation plus preservation/qualification, not a config switch verified here.

## Search boundary

Targeted open-PR searches: qwen4exp+nextn (1hit, unrelated dense qwen35 #4845), embedded+MTP (3hits, unrelated grammar/RDNA4/SYCL),49+MTP(46hits, #6433 inspected),compat-bf16(5hits),native+projections+Q5_K(4hits). Retrieved complete PR6433 body, changed files and exact helper source. No reviewed current open candidate supplies lossless native Q5_K/Q8_0 small MTP projections and untouched embedded49-block qwen4exp support. This is a bounded targeted negative finding, not proof no private branch could exist.

Keep published0.1.69 and main as installed comparison baselines, but mark exact checkpoint qualification FAILED/BLOCKED and downstream matched inference/ROI campaigns NOT RUN. Successful --version or CUDA detection does not change compatibility status.
