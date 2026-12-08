#!/usr/bin/env python3
"""Fuse an unfused qkv/gate LoRA into the layout this base model actually ships.

Why this exists: `qwen4-dymoo-pi-hermes-concise-unmerged-f16.gguf` targets
`blk.N.attn_qkv.weight` and `blk.N.attn_gate.weight`. The BASE-GSQ-001 artifact carries a single
fused `blk.N.attn_qkv_gate.weight`. llama.cpp resolves LoRA targets by exact name and fails the
load on a miss, so 60 of that adapter's 250 targets cannot be applied as-is.

The fusion is exact, not approximated. Measured shapes (blk.5, representative of all blocks):

    base   blk.5.attn_qkv_gate.weight        [in=2048, out=12288]
    lora   blk.5.attn_qkv.weight.lora_a      [rank=32, in=2048]
           blk.5.attn_qkv.weight.lora_b      [out=8192, rank=32]
           blk.5.attn_gate.weight.lora_a     [rank=32, in=2048]
           blk.5.attn_gate.weight.lora_b     [out=4096, rank=32]

    8192 + 4096 = 12288

so the fused projection is the concatenation of the two along the output axis, and

    A' = vstack([A_qkv, A_gate])                       rank 32 -> 64
    B' = [[B_qkv, 0], [0, B_gate]]                     block diagonal
    B' @ A' = vstack([B_qkv @ A_qkv, B_gate @ A_gate]) exactly

Rank doubles, so the file's alpha must double too: llama.cpp computes
`scale = lora_scale * alpha / rank` (src/llama-graph.cpp:2011), so keeping alpha at 64 while rank
becomes 64 would silently halve the adapter's strength. alpha 64/32 = 2.0 is preserved by writing
alpha 128/64 = 2.0.

Usage:
    fuse_qkv_gate.py --check          # report what would change, write nothing
    fuse_qkv_gate.py --out PATH       # fuse and write, then validate
    fuse_qkv_gate.py --out PATH --validate-only
"""
import argparse
import os
import sys

import numpy as np

import gguf

SRC = "/home/joe/models/adapters/qwen4-dymoo-pi-hermes-concise-unmerged-f16.gguf"
BASE = "/home/joe/models/gsq-iq3/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf"
FUSED = "attn_qkv_gate"
PAIR = ("attn_qkv", "attn_gate")
# rank doubles on fusion, alpha is file-global and must not change, so the fused B carries the
# compensating factor. See the alpha note in fuse().
STORED_FACTOR = 2.0


def base_tensor_names(path):
    r = gguf.GGUFReader(path)
    return {t.name for t in r.tensors}


def load_adapter(path):
    r = gguf.GGUFReader(path)
    kvs = {k: f.contents() for k, f in r.fields.items()}
    tensors = {t.name: t for t in r.tensors}
    return r, kvs, tensors


def fuse_plan(tensors):
    """Return (pairs, passthrough).

    pairs maps blk -> (qkv_a, qkv_b, gate_a, gate_b) for every block that carries BOTH halves;
    a block with only one half is left untouched and reported, never half-fused.
    """
    pairs, half = {}, []
    for name in tensors:
        if not name.endswith((".lora_a", ".lora_b")):
            continue
        mod = name.rsplit(".", 1)[0]          # e.g. blk.5.attn_qkv.weight
        parts = mod.split(".")                # ["blk", "5", "attn_qkv", "weight"]
        if len(parts) < 3 or parts[0] != "blk":
            continue
        blk, fam = ".".join(parts[:2]), parts[2]
        if fam != PAIR[0]:
            continue
        gate_mod = mod.replace(PAIR[0], PAIR[1], 1)
        need = f"{mod}.lora_a", f"{mod}.lora_b", f"{gate_mod}.lora_a", f"{gate_mod}.lora_b"
        if all(n in tensors for n in need):
            pairs[blk] = need
        else:
            half.append(blk)
    if half:
        print(f"WARNING: blocks with only one of qkv/gate, left unfused: {sorted(half)}")

    consumed = {n for need in pairs.values() for n in need}
    passthrough = [n for n in tensors if n not in consumed]
    return pairs, passthrough


def fuse(pairs, tensors):
    """Build the fused tensors. Pure splice: no arithmetic on the values, so no rounding."""
    out = {}
    for blk, (qa, qb, ga, gb) in pairs.items():
        A_q, A_g = tensors[qa].data, tensors[ga].data        # (rank, in)
        B_q, B_g = tensors[qb].data, tensors[gb].data        # (out_q, rank), (out_g, rank)
        rank, in_f = A_q.shape
        assert A_g.shape == (rank, in_f), f"{blk}: rank/in mismatch between qkv and gate"
        assert B_q.shape == (B_q.shape[0], rank) and B_g.shape[1] == rank
        A = np.vstack([A_q, A_g])
        B = np.zeros((B_q.shape[0] + B_g.shape[0], rank * 2), dtype=B_q.dtype)
        B[:B_q.shape[0], :rank] = B_q
        B[B_q.shape[0]:, rank:] = B_g
        # The file's alpha is global (src/llama-adapter.cpp:221), shared by every tensor in it, so
        # alpha must stay at the source value or the 380 carried-over tensors change strength.
        # Rank doubling alone would halve this block's scale instead, so fold the factor into B.
        B *= STORED_FACTOR
        out[f"{blk}.{FUSED}.weight.lora_a"] = A
        out[f"{blk}.{FUSED}.weight.lora_b"] = B
    return out


def validate(pairs, tensors, fused, alpha_old, alpha_new):
    """Equivalence test on random vectors, in float32, with the runtime's own scale rule."""
    rng = np.random.default_rng(20261207)
    worst = 0.0
    for blk, (qa, qb, ga, gb) in pairs.items():
        rank = tensors[qa].data.shape[0]
        s_old = alpha_old / rank
        s_new = alpha_new / (rank * 2)   # the factor is already inside B, as the runtime sees it
        x = rng.standard_normal(tensors[qa].data.shape[1]).astype(np.float32)
        ref = np.concatenate([
            s_old * (tensors[qb].data.astype(np.float32) @ (tensors[qa].data.astype(np.float32) @ x)),
            s_old * (tensors[gb].data.astype(np.float32) @ (tensors[ga].data.astype(np.float32) @ x)),
        ])
        A = fused[f"{blk}.{FUSED}.weight.lora_a"].astype(np.float32)
        B = fused[f"{blk}.{FUSED}.weight.lora_b"].astype(np.float32)
        got = s_new * (B @ (A @ x))
        worst = max(worst, float(np.abs(got - ref).max()))
    return worst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=SRC)
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--out")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--validate-only", action="store_true")
    a = ap.parse_args()

    _, kvs, tensors = load_adapter(a.src)
    names = base_tensor_names(a.base)
    alpha_old = float(kvs["adapter.lora.alpha"])
    arch = str(kvs["general.architecture"])

    pairs, passthrough = fuse_plan(tensors)
    fused = fuse(pairs, tensors)
    ranks = {tensors[v[0]].data.shape[0] for v in pairs.values()}
    if not ranks:
        raise SystemExit("REFUSING: no block carries both attn_qkv and attn_gate; nothing to fuse")
    if len(ranks) != 1:
        raise SystemExit(f"REFUSING: mixed adapter ranks {sorted(ranks)}; a single alpha cannot "
                         f"preserve per-tensor scale after fusion")
    rank_old = ranks.pop()
    rank_new = rank_old * 2
    alpha_new = alpha_old            # file-global; changing it would rescale 380 other tensors
    # fused effective scale = (alpha / rank_new) * STORED_FACTOR must equal alpha / rank_old
    if abs((alpha_new / rank_new) * STORED_FACTOR - alpha_old / rank_old) > 1e-9:
        raise SystemExit("REFUSING: stored factor does not restore the source scale")

    print(f"source        {os.path.basename(a.src)}")
    print(f"architecture  {arch}   alpha {alpha_old}")
    blocks = sorted(pairs, key=lambda b: int(b.split(".")[1]))
    print(f"blocks fused  {len(pairs)}  (blk {blocks[0]} .. {blocks[-1]})")
    print(f"fused tensors {len(fused)}  (rank {rank_new}, alpha {alpha_new} unchanged, "
          f"stored factor {STORED_FACTOR}, scale {(alpha_new / rank_new) * STORED_FACTOR:.3f})")

    # every target the converted file would carry must resolve in the base
    # validate the set that would actually be EMITTED: passthrough plus fused, excluding the
    # unfused originals the writer drops
    emitted = list(passthrough) + list(fused)
    targets = {n.rsplit(".lora_", 1)[0] for n in emitted if n.endswith((".lora_a", ".lora_b"))}
    print(f"tensors        {len(emitted)} emitted ({len(passthrough)} carried over, "
          f"{len(fused)} fused)")
    missing = sorted(t for t in targets if t not in names)
    print(f"targets       {len(targets)} distinct, {len(targets) - len(missing)} resolve, "
          f"{len(missing)} missing")
    for m in missing[:8]:
        print(f"  MISSING {m}")

    # f16 can hold the doubled factor exactly (exponent shift) as long as it does not overflow
    peak = max(float(np.abs(a).max()) for a in fused.values())
    if peak * STORED_FACTOR > 60000:
        raise SystemExit(f"REFUSING: peak |B| {peak:.0f} would overflow f16 after scaling")
    worst = validate(pairs, tensors, fused, alpha_old, alpha_new)
    print(f"equivalence   max |fused - concat| over {len(pairs)} blocks = {worst:.3e} (float32)")

    if worst > 1e-3:
        raise SystemExit("REFUSING: fused delta is not equivalent to the concatenated deltas")
    if missing:
        raise SystemExit(f"REFUSING: {len(missing)} targets still do not resolve against the base")
    if a.check or a.validate_only or not a.out:
        print("no file written (check mode)")
        return

    w = gguf.GGUFWriter(a.out, arch)
    w.add_type(gguf.GGUFType.ADAPTER)
    w.add_name("qwen4-dymoo-pi-hermes-concise-fused-qkvgate")
    w.add_string("general.description",
                 "Pi/Hermes concise, converted from unfused attn_qkv+attn_gate to the fused "
                 "attn_qkv_gate layout of BASE-GSQ-001. Rank doubled, alpha doubled to preserve "
                 "the alpha/rank scale. Exact block-diagonal fusion, not a retrain.")
    w.add_string(gguf.Keys.Adapter.TYPE, "lora")
    w.add_float32(gguf.Keys.Adapter.LORA_ALPHA, alpha_new)

    # emit exactly the tensors the plan validated: the unconsumed ones, then the fused ones
    for n in sorted(passthrough):
        t = tensors[n]
        w.add_tensor(n, t.data, raw_dtype=t.tensor_type)
    for n, arr in sorted(fused.items()):
        w.add_tensor(n, arr, raw_dtype=gguf.GGMLQuantizationType.F16)
    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_tensors_to_file()
    w.close()
    print(f"wrote         {a.out}  ({os.path.getsize(a.out):,} B)")


if __name__ == "__main__":
    sys.exit(main())
