# LoRA adapter compatibility — measured, not assumed

2026-12-07. Every number below came from reading the GGUF headers of the adapter and the base
model with `tools/gguf_inspect.py`, not from publisher prose. Verification method: normalise
`blk.<n>.` to `blk.N.` on both sides, then check that every adapter target module name exists
in the base model's tensor inventory.

Base: `Qwen4-35B-A3B-GSQ-RCO-IQ3_S` — 911 tensors, architecture `qwen4exp`, 48 distinct
normalised patterns.

## Adapters present locally

| file | tensors | rank | alpha | implied scale | expert-targeted |
|---|---|---|---|---|---|
| `models/loras/kvlink_glue_dpo_v4_nomoe.gguf` | 424 | 16 (100 tensors) and 8 (112) | 16.0 | 1.000 and 2.000 | 0 |
| `models/adapters/qwen4-dymoo-pi-hermes-concise-unmerged-f16.gguf` | 500 | 32 | 64.0 | 2.000 | 0 |

## Exact-target result (authoritative)

The first version of this note matched **normalised** names (`blk.<n>.` collapsed to `blk.N.`),
which is not the rule llama.cpp applies. llama.cpp resolves each exact numbered target and fails
the adapter load on a missing one, so the check was redone against all 911 base tensor names.

    base: 911 exact tensor names, blocks 0..40 (41 blocks)

    KVLink Glue DPO v4   212 distinct exact targets, 212 present, 0 missing
    Pi/Hermes concise    250 distinct exact targets, 190 present, 60 missing
                         missing: attn_gate.weight x30, attn_qkv.weight x30, across 30 of 41 blocks

The normalised check gave KVLink 11/11 and Pi 8/10 and named only two missing modules; the exact
check shows the Pi adapter misses 60 individual tensors. Both say "cannot be applied whole", but
only the exact numbers say how much would be silently dropped, and a loader that skipped rather
than failed would drop a quarter of it.

## KVLink Glue DPO v4 (nomoe) — name-compatible, exactly

All 212 targets resolve. That includes the `hc_attn_*` tensors, which are real
(`blk.N.hc_attn_down_inject.weight`, `blk.N.hc_attn_up.weight`, `blk.N.hc_attn_norm.weight`,
and the `hc_ffn_*` family).

Two things matter before it is loaded:

1. **Mixed ranks against a single alpha.** 100 tensors are rank 16 and 112 are rank 8, but the
   file declares one global `adapter.lora.alpha = 16.0`. So the effective scale is 1.000 on the
   rank-16 tensors and 2.000 on the rank-8 ones. Any per-adapter scale sweep must account for
   both, and a "scale 1.0" arm is not uniform across the adapter.
2. **No routed-expert targets.** The `nomoe` suffix is accurate: zero tensors touch
   `ffn_*_exps`. It can change attention and the hidden-correction path; it cannot change
   routed-expert behaviour in a 512-expert MoE. Claims about expert-level quality effects from
   this adapter would be unfounded.

## Pi/Hermes concise — name-incompatible in part

`general.name = Qwen/Qwen4-35B-A3B`, architecture matches, rank 32 / alpha 64 / scale 2.000.

**60 of its 250 exact targets do not exist in the base artifact:**

    absent: blk.<n>.attn_qkv.weight   (30 blocks)
    absent: blk.<n>.attn_gate.weight  (30 blocks)

The base carries the **fused** `blk.N.attn_qkv_gate.weight` instead. The adapter was trained
against an unfused Qwen4 layout; this GGUF build fused those two projections. The other eight
targets (attention q/k/v/output, `ssm_out`, and the three `ffn_*_shexp` shared-expert tensors)
do match.

Consequence: this adapter cannot be applied whole to BASE-GSQ-001. Either llama.cpp refuses the
file, or it applies 8 of 10 module families and silently omits the fused qkv/gate deltas. Which
one happens must be determined by loading it, not by reading the file — but the arm must not be
ranked as "Pi/Hermes xhigh applied" until that is resolved, and a partial application is a
different experiment from the one the queue describes.

Note also that all its FFN targets are `shexp` (shared expert). Like KVLink, it does not touch
the routed experts.

## Consequence for the experiment queue

- EXP-01 (Pi-Agent v3.0) and EXP-04 (Hermes-adapted xhigh) cannot be admitted on tensor-name
  evidence until the mismatch is resolved or the load behaviour is characterised.
- EXP-03 (KVLink Glue DPO v4) is name-compatible but must be run with both effective scales
  recorded (1.0 and 2.0), and its claims limited to non-expert modules.
- EXP-07 (scale sweep) applies to KVLink only, with the mixed-rank caveat.
- EXP-14 provenance checks now have a concrete criterion: an adapter is admissible when every
  target module name resolves in the base, rank and alpha are known, and expert targeting is
  stated. Both local adapters fail the "expert targeting" expectation if the goal is MoE
  behaviour change.

## Not yet determined

- Whether **this fork** hard-fails or silently skips an unmatched target. Upstream llama.cpp
  validates every target and fails the load (llama-adapter.cpp, reviewed 2026-12-07), but the
  installed `build-sm120` is a Qwen4 fork and its behaviour is unverified. A bounded load test on
  an idle lane is required; none is available during the frozen interval.
- Whether either adapter's `general.name`/base metadata pins an exact base revision. KVLink
  declares no base model at all beyond the architecture, so its provenance rests on the
  publisher, not on the file.
