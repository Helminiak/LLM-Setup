#!/usr/bin/env python3
"""Verify a fused adapter against the unfused source it claims to reproduce.

The fusion test that matters is not "does the script think it worked" but "do the two FILES
produce the same projection delta". This reads both files, applies each adapter to the same
random input at the runtime's own scale rule (alpha/rank), and compares the resulting rows.

Also checks the things a loader would reject: metadata, tensor count, shapes, and that every
target module name exists in the base model.
"""
import argparse
import sys

import numpy as np

import gguf

BASE = "/home/joe/models/gsq-iq3/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf"
SRC = "/home/joe/models/adapters/qwen4-dymoo-pi-hermes-concise-unmerged-f16.gguf"
FUSED = "/home/joe/models/loras/converted/qwen4-pi-hermes-concise-fused-qkvgate.gguf"
FUSED_MOD = "attn_qkv_gate"


def read(path):
    r = gguf.GGUFReader(path)
    kv = {k: f.contents() for k, f in r.fields.items()}
    t = {x.name: x for x in r.tensors}
    return kv, t


def targets(tensors):
    return {n.rsplit(".lora_", 1)[0] for n in tensors if n.endswith((".lora_a", ".lora_b"))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=SRC)
    ap.add_argument("--fused", default=FUSED)
    ap.add_argument("--base", default=BASE)
    a = ap.parse_args()
    failures = []

    def check(name, ok, detail=""):
        print(f"{name:34} {'PASS' if ok else 'FAIL'}   {detail}")
        if not ok:
            failures.append(name)

    ks, ts = read(a.src)
    kf, tf = read(a.fused)
    kb, tb = read(a.base)

    s_alpha = float(ks["adapter.lora.alpha"])
    f_alpha = float(kf["adapter.lora.alpha"])
    check("fused.alpha_unchanged", abs(f_alpha - s_alpha) < 1e-9,
          f"{s_alpha} (file-global alpha must not change; 380 carried tensors share it)")

    # ---- metadata ---------------------------------------------------------
    check("fused.architecture", str(kf["general.architecture"]) == str(ks["general.architecture"]),
          f"{kf['general.architecture']}")
    check("fused.adapter.type", str(kf["adapter.type"]) == "lora", str(kf["adapter.type"]))
    check("fused.general.type", str(kf["general.type"]) == "adapter", str(kf["general.type"]))

    # ---- names ------------------------------------------------------------
    base_names = set(tb)
    t_fused = targets(tf)
    missing = sorted(t for t in t_fused if t not in base_names)
    check("fused.targets_resolve", not missing,
          f"{len(t_fused)} targets, {len(missing)} missing")
    for m in missing[:5]:
        print(f"    missing {m}")
    leftover = [n for n in tf if ".attn_qkv.weight.lora" in n or ".attn_gate.weight.lora" in n]
    check("fused.no_unfused_attn", not leftover, f"{len(leftover)} unfused attn tensors left")

    # ---- per-block equivalence from the two files --------------------------
    rng = np.random.default_rng(20261207)
    worst, blocks, factors = 0.0, 0, []
    in_f = None
    for name in sorted(tf):
        if not name.endswith(f"{FUSED_MOD}.weight.lora_a"):
            continue
        blk = name.split(".attn_")[0]
        qa, qb = f"{blk}.attn_qkv.weight.lora_a", f"{blk}.attn_qkv.weight.lora_b"
        ga, gb = f"{blk}.attn_gate.weight.lora_a", f"{blk}.attn_gate.weight.lora_b"
        if not all(n in ts for n in (qa, qb, ga, gb)):
            continue
        r_src = ts[qa].data.shape[0]
        s_old = s_alpha / r_src
        A = tf[name].data.astype(np.float32)
        B = tf[name.replace("lora_a", "lora_b")].data.astype(np.float32)
        s_new = f_alpha / A.shape[0]
        if in_f is None:
            in_f = A.shape[1]
            check("fused.rank_doubled", A.shape[0] == r_src * 2, f"{r_src} -> {A.shape[0]}")
            # block-diagonal means the qkv rows are blind to the gate rank-half and vice versa.
            # Asserted directly on the stored factors, not inferred from a product.
            out_q = ts[qb].data.shape[0]
            zero_a = float(np.abs(B[:out_q, r_src:]).max())
            zero_b = float(np.abs(B[out_q:, :r_src]).max())
            check("fused.offdiag_zero", zero_a == 0.0 and zero_b == 0.0,
                  f"qkv-half {zero_a:.1e}, gate-half {zero_b:.1e}")
        x = rng.standard_normal(in_f).astype(np.float32)
        ref = np.concatenate([
            s_old * (ts[qb].data.astype(np.float32) @ (ts[qa].data.astype(np.float32) @ x)),
            s_old * (ts[gb].data.astype(np.float32) @ (ts[ga].data.astype(np.float32) @ x)),
        ])
        got = s_new * (B @ (A @ x))
        # measure the factor the file actually applies instead of assuming it
        k = float(got @ ref / (ref @ ref))
        factors.append(k)
        residual = float(np.abs(got - k * ref).max() / max(float(np.abs(ref).max()), 1e-12))
        worst = max(worst, residual)
        blocks += 1
    check("fused.equivalence_all_blocks", worst < 1e-3,
          f"{blocks} blocks, max relative residual = {worst:.3e}")
    # k is the ratio of the fused delta to the source delta, both evaluated the way the runtime
    # scales them (alpha/rank). k == 1.0 means the adapter's strength survived the conversion:
    # rank doubled, alpha stayed global, and B carries the compensating factor.
    want_k = 1.0
    spread = max(factors) - min(factors) if factors else 1.0
    check("fused.factor_uniform", spread < 1e-3, f"spread {spread:.2e} across {len(factors)} blocks")
    check("fused.factor_value", factors and abs(factors[0] - want_k) < 1e-3,
          f"measured {factors[0]:.6f}, expected {want_k}")
    check("fused.blocks_compared", blocks >= 30, f"{blocks} blocks")

    # ---- completeness: the emitted set must be exactly the expected set ----
    consumed = {n for n in ts if ".attn_qkv.weight.lora" in n or ".attn_gate.weight.lora" in n}
    fused_names = {n for n in tf if FUSED_MOD in n}
    expected = (set(ts) - consumed) | fused_names
    extra = sorted(set(tf) - expected)
    absent = sorted(expected - set(tf))
    check("fused.tensor_set_complete", not extra and not absent,
          f"expected {len(expected)}, found {len(tf)}, extra {len(extra)}, absent {len(absent)}")
    for n in (extra + absent)[:4]:
        print(f"    {'extra' if n in extra else 'absent'} {n}")
    check("fused.tensor_count", len(tf) == len(expected), f"{len(tf)}")

    # ---- passthrough integrity -------------------------------------------
    pass_names = [n for n in tf if n not in {f"{b}.{FUSED_MOD}.weight.{s}" for b in
                  {x.split('.attn_')[0] for x in tf if FUSED_MOD in x}
                  for s in ("lora_a", "lora_b")}]
    bad = []
    for n in pass_names:
        if n not in ts:
            bad.append(n)
        elif not np.array_equal(tf[n].data, ts[n].data):
            bad.append(n)
    check("fused.passthrough_identical", not bad,
          f"{len(pass_names)} carried tensors, {len(bad)} differ")
    # carried tensors share the file-global alpha; unchanged bytes means unchanged rank and
    # therefore unchanged effective scale, which is the invariant the alpha choice protects
    rank_changes = [n for n in pass_names if n.endswith("lora_a") and
                    ts[n].data.shape != tf[n].data.shape]
    check("fused.passthrough_scale_intact", not rank_changes,
          f"{len(rank_changes)} carried lora_a tensors changed rank")
    # effective scale of a carried tensor is alpha/rank: same alpha, same rank, same strength.
    # Asserted as a number, because "bytes identical" only implies it while alpha is global.
    carried_ranks = {ts[n].data.shape[0] for n in pass_names if n.endswith("lora_a")}
    eff = {round(f_alpha / r, 6) for r in carried_ranks}
    src_eff = {round(s_alpha / r, 6) for r in carried_ranks}
    check("fused.passthrough_effective_scale", eff == src_eff,
          f"alpha/rank {sorted(src_eff)} -> {sorted(eff)}")

    print()
    if failures:
        print(f"RESULT: FAIL ({len(failures)}): {', '.join(failures)}")
        return 1
    print(f"RESULT: PASS — fused adapter reproduces the source exactly across {blocks} blocks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
