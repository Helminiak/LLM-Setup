"""Negative control: write a deliberately corrupted fused adapter and check that verify_fused
rejects it. If this passes verification, the verifier is not measuring anything.

Corruption: put the gate block where the qkv block belongs and vice versa (a real possibility if
create_merged's argument order were reversed).
"""
import numpy as np
import gguf

SRC = "/home/joe/models/adapters/qwen4-dymoo-pi-hermes-concise-unmerged-f16.gguf"
OUT = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/corrupt_swapped.gguf"


def main():
    r = gguf.GGUFReader(SRC)
    kv = {k: f.contents() for k, f in r.fields.items()}
    tensors = {t.name: t for t in r.tensors}
    blocks = sorted({n.split(".")[1] for n in tensors
                     if n.endswith(("attn_qkv.weight.lora_a", "attn_gate.weight.lora_a"))},
                    key=int)
    fused = {}
    for blk in blocks:
        qa, qb = f"blk.{blk}.attn_qkv.weight.lora_a", f"blk.{blk}.attn_qkv.weight.lora_b"
        ga, gb = f"blk.{blk}.attn_gate.weight.lora_a", f"blk.{blk}.attn_gate.weight.lora_b"
        if not all(n in tensors for n in (qa, qb, ga, gb)):
            continue
        A_q, A_g = tensors[qa].data, tensors[ga].data
        B_q, B_g = tensors[qb].data, tensors[gb].data
        rank = A_q.shape[0]
        A = np.vstack([A_g, A_q])                       # SWAPPED rank halves
        B = np.zeros((B_q.shape[0] + B_g.shape[0], rank * 2), dtype=np.float16)
        B[:B_g.shape[0], :rank] = B_g * np.float16(2.0)  # SWAPPED block order
        B[B_g.shape[0]:, rank:] = B_q * np.float16(2.0)
        fused[f"blk.{blk}.attn_qkv_gate.weight.lora_a"] = A
        fused[f"blk.{blk}.attn_qkv_gate.weight.lora_b"] = B

    consumed = {n for n in tensors if ".attn_qkv.weight.lora" in n or ".attn_gate.weight.lora" in n}
    w = gguf.GGUFWriter(OUT, str(kv["general.architecture"]))
    w.add_type(gguf.GGUFType.ADAPTER)
    w.add_name("deliberately-corrupted-negative-control")
    w.add_string(gguf.Keys.Adapter.TYPE, "lora")
    w.add_float32(gguf.Keys.Adapter.LORA_ALPHA, float(kv["adapter.lora.alpha"]))
    for n in sorted(tensors):
        if n in consumed:
            continue
        w.add_tensor(n, tensors[n].data, raw_dtype=tensors[n].tensor_type)
    for n, arr in sorted(fused.items()):
        w.add_tensor(n, arr, raw_dtype=gguf.GGMLQuantizationType.F16)
    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_tensors_to_file()
    w.close()
    print(f"wrote corrupted control: {OUT}")


if __name__ == "__main__":
    main()
