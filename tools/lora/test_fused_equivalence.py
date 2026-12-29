#!/usr/bin/env python3
"""Independent equivalence test: unfused Pi-Hermes LoRA -> fused attn_qkv_gate LoRA (qwen4exp).

Run:  python3 tools/lora/test_fused_equivalence.py [-v]

What this checks, from the two GGUF files only (it does not import or reuse the conversion tool):

  runtime semantics (tandem-base src/llama-graph.cpp build_lora_mm, src/llama-adapter.h get_scale):
      y += adapter_scale * (alpha / rank) * B @ (A @ x),   rank = ggml lora_b->ne[0], alpha = global KV
  fused layout (tandem-base src/models/qwen4exp.cpp build_qkvz, conversion/qwen4exp.py _merge_shared_input):
      attn_qkv_gate = rows [attn_qkv (key_dim*2 + value_dim) | attn_gate (value_dim)], recurrent layers only

  For every source module the effective dense delta (alpha_src/r_src) * B @ A is computed in float64 and
  compared with the rows of the artifact's effective delta (alpha_art/r_art) * B' @ A' that the runtime
  reads for that module. Structure (counts, dtypes, ranks, one-to-one mapping, no double writes, no extra
  tensors) is checked separately. Negative controls mutate the artifact in memory and must FAIL.

Environment overrides:
  LORA_SRC / LORA_SRC_SHA256       source adapter (default: the pinned unmerged Pi-Hermes f16 file)
  LORA_FUSED / LORA_FUSED_SHA256   fused artifact under test (default: the pinned converted file)
  LORA_BASE                        optional base GGUF shard holding the trunk tensors (header only is read)
  GGUF_PY                          path to gguf-py (default /home/joe/src/llama-gyro-main/gguf-py)
"""
import os
import sys

# Multi-threaded BLAS spins in the kernel on a loaded host (measured: 8 min sys time); one thread is as fast.
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

# The first python3 on PATH in the Hermes environment has no numpy; fall back to the system one once.
try:
    import numpy as np
except ImportError:  # pragma: no cover - environment dependent
    _alt = "/usr/bin/python3"
    if os.path.exists(_alt) and not os.environ.get("_LORA_TEST_REEXEC") and \
            os.path.realpath(sys.executable) != os.path.realpath(_alt):
        os.environ["_LORA_TEST_REEXEC"] = "1"
        os.execv(_alt, [_alt] + sys.argv)
    raise

import hashlib
import re
import unittest

sys.path.insert(0, os.environ.get("GGUF_PY", "/home/joe/src/llama-gyro-main/gguf-py"))
from gguf import GGUFReader  # noqa: E402

DEFAULT_SRC = "/home/joe/models/adapters/qwen4-dymoo-pi-hermes-concise-unmerged-f16.gguf"
DEFAULT_SRC_SHA = "017e35fd7c0659c898496ac9e05b7582016eebe2d6c8f456a00f5762611d3073"
DEFAULT_FUSED = "/home/joe/models/loras/converted/qwen4-pi-hermes-concise-fused-qkvgate.gguf"
DEFAULT_FUSED_SHA = "6089d685da82553dc79c58a7df8669448df3da19cd04c907298f4523c2bf715a"
DEFAULT_BASE = "/home/joe/models/gsq-iq3/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf"

SRC = os.environ.get("LORA_SRC", DEFAULT_SRC)
FUSED = os.environ.get("LORA_FUSED", DEFAULT_FUSED)
BASE = os.environ.get("LORA_BASE", DEFAULT_BASE)
SRC_SHA = os.environ.get("LORA_SRC_SHA256", DEFAULT_SRC_SHA if SRC == DEFAULT_SRC else "")
FUSED_SHA = os.environ.get("LORA_FUSED_SHA256", DEFAULT_FUSED_SHA if FUSED == DEFAULT_FUSED else "")

# Qwen4-35B-A3B (qwen4exp) geometry, stated independently and cross-checked against the files.
N_LAYER = 40                 # trunk layers (block 40 is the MTP layer, never targeted)
FULL_ATTN_INTERVAL = 4       # layer i is full attention iff (i + 1) % 4 == 0
N_EMBD = 2048
LIN_N_K_HEADS, LIN_HEAD_K = 16, 128      # ssm.group_count, ssm.state_size
LIN_N_V_HEADS, LIN_HEAD_V = 32, 128      # ssm.time_step_rank, inner_size / time_step_rank
KEY_DIM = LIN_N_K_HEADS * LIN_HEAD_K     # 2048
VALUE_DIM = LIN_N_V_HEADS * LIN_HEAD_V   # 4096
N_QKV = 2 * KEY_DIM + VALUE_DIM          # 8192
N_Z = VALUE_DIM                          # 4096 (gate / z)
FA_N_HEAD, FA_N_HEAD_KV, FA_HEAD = 16, 2, 256   # full attention, GQA 8:1; attn_q = [q|gate] per head

# Relative Frobenius error allowed per source module. A correct f16 conversion is exact (0.0) when the
# scale fold is a power of two; 1e-3 leaves room for a correct converter that rounds once to f16.
REL_TOL = 1e-3


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 24), b""):
            h.update(chunk)
    return h.hexdigest()


class Adapter:
    """A LoRA GGUF reduced to what the runtime uses: global alpha and (A, B) per target, in float64.

    numpy views of ggml tensors are row-major with reversed dims, so lora_a (ne [n_in, r]) is A (r, n_in)
    and lora_b (ne [r, n_out]) is B (n_out, r); the runtime's rank is lora_b ne[0] = B.shape[1].
    """

    def __init__(self, path=None):
        self.path = path
        self.meta, self.names, self.dtypes, self.shapes = {}, [], {}, {}
        self.pairs = {}
        if path is None:
            return
        r = GGUFReader(path)
        for k, f in r.fields.items():
            if k.startswith("GGUF."):
                continue
            try:
                self.meta[k] = f.contents()
            except Exception:  # pragma: no cover
                self.meta[k] = None
        raw = {}
        for t in r.tensors:
            self.names.append(t.name)
            self.dtypes[t.name] = t.tensor_type.name
            self.shapes[t.name] = tuple(int(x) for x in t.shape)  # ggml ne order
            raw[t.name] = np.asarray(t.data, dtype=np.float64)
        for n in self.names:
            m = re.fullmatch(r"(.+)\.lora_([ab])", n)
            if not m:
                continue
            a_b = self.pairs.setdefault(m.group(1), [None, None])
            a_b[0 if m.group(2) == "a" else 1] = raw[n]

    @property
    def alpha(self):
        return float(self.meta.get("adapter.lora.alpha") or 0.0)

    def scale(self, target):
        """Runtime scale at adapter_scale = 1: alpha / rank, rank = B.shape[1] (lora_b ne[0])."""
        A, B = self.pairs[target]
        rank = B.shape[1]
        return self.alpha / rank if self.alpha else 1.0

    def clone(self):
        c = Adapter()
        c.path = self.path
        c.meta = dict(self.meta)
        c.names = list(self.names)
        c.dtypes = dict(self.dtypes)
        c.shapes = dict(self.shapes)
        c.pairs = {k: [v[0].copy(), v[1].copy()] for k, v in self.pairs.items()}
        return c


def layer_of(target):
    m = re.match(r"blk\.(\d+)\.", target)
    return int(m.group(1)) if m else None


def is_recurrent(il):
    return il < N_LAYER and (il + 1) % FULL_ATTN_INTERVAL != 0


def expected_mapping(src):
    """Source target -> (destination target, first row). Derived from the runtime, not from the converter."""
    mapping = {}
    for t in src.pairs:
        il = layer_of(t)
        m = re.fullmatch(r"blk\.(\d+)\.(attn_qkv|attn_gate)\.weight", t)
        if m and il is not None and is_recurrent(il):
            dest = f"blk.{il}.attn_qkv_gate.weight"
            mapping[t] = (dest, 0 if m.group(2) == "attn_qkv" else N_QKV)
        else:
            mapping[t] = (t, 0)
    return mapping


def row_blocks(dest, n_out):
    """Named row blocks for locating a disagreement inside a destination."""
    if dest.endswith("attn_qkv_gate.weight"):
        return [("q", 0, KEY_DIM), ("k", KEY_DIM, 2 * KEY_DIM), ("v", 2 * KEY_DIM, N_QKV), ("gate", N_QKV, N_QKV + N_Z)]
    return [("all", 0, n_out)]


def verify(src, art, rel_tol=REL_TOL, dense=False, only=None):
    """Return (failures, report). failures is empty iff art is a correct conversion of src.

    dense=True forms every delta in float64 (gives max |diff| and bit-exactness); dense=False computes the
    same relative Frobenius error through Gram matrices (fast; used for the negative controls).
    only: optional set of source targets to restrict the numeric comparison to (structure is always full).
    """
    fails = []
    report = {"modules": [], "max_abs": 0.0, "max_rel": 0.0, "exact": True}

    # --- metadata
    for k, want in (("general.architecture", "qwen4exp"), ("general.type", "adapter"), ("adapter.type", "lora")):
        if art.meta.get(k) != want:
            fails.append(f"meta {k}={art.meta.get(k)!r}, want {want!r}")
        if src.meta.get(k) != want:
            fails.append(f"source meta {k}={src.meta.get(k)!r}, want {want!r}")

    # --- tensor-level structure of the artifact
    if len(art.names) != len(set(art.names)):
        dup = sorted({n for n in art.names if art.names.count(n) > 1})
        fails.append(f"duplicate tensor names (destination written twice): {dup[:5]}")
    for n in art.names:
        if not re.fullmatch(r".+\.lora_[ab]", n):
            fails.append(f"unexpected tensor {n}")
        elif art.dtypes.get(n) != "F16":
            fails.append(f"dtype {n}={art.dtypes.get(n)}, want F16")
    for t, (A, B) in art.pairs.items():
        if A is None or B is None:
            fails.append(f"incomplete pair {t}")
        elif A.ndim != 2 or B.ndim != 2 or A.shape[0] != B.shape[1]:
            fails.append(f"rank mismatch {t}: A{A.shape} B{B.shape}")
    for t, (A, B) in src.pairs.items():
        if A is None or B is None or A.shape[0] != B.shape[1]:
            fails.append(f"source pair malformed {t}")

    # --- mapping: one destination per source target, disjoint row ranges that tile each destination
    mapping = expected_mapping(src)
    dest_rows = {}
    for t, (dest, r0) in mapping.items():
        dest_rows.setdefault(dest, []).append((r0, r0 + src.pairs[t][1].shape[0], t))
    for dest, segs in dest_rows.items():
        segs.sort()
        pos = 0
        for a, b, t in segs:
            if a != pos:
                fails.append(f"{dest}: rows [{pos},{a}) not covered / overlap at {t}")
            pos = b
        if dest in art.pairs and art.pairs[dest][1] is not None and art.pairs[dest][1].shape[0] != pos:
            fails.append(f"{dest}: artifact has {art.pairs[dest][1].shape[0]} rows, sources tile {pos}")
    extra = sorted(set(art.pairs) - set(dest_rows))
    missing = sorted(set(dest_rows) - set(art.pairs))
    if extra:
        fails.append(f"artifact has {len(extra)} targets the source does not account for: {extra[:5]}")
    if missing:
        fails.append(f"artifact lacks {len(missing)} expected destinations: {missing[:5]}")
    if len(art.names) != 2 * len(dest_rows):
        fails.append(f"tensor count {len(art.names)}, want {2 * len(dest_rows)}")
    if fails:
        return fails, report

    # --- numerics: every source module against the rows the runtime reads for it
    for t, (dest, r0) in sorted(mapping.items()):
        if only is not None and t not in only:
            continue
        As, Bs = src.pairs[t]
        Aa, Ba = art.pairs[dest]
        if Aa.shape[1] != As.shape[1]:
            fails.append(f"{t}: n_in {Aa.shape[1]} vs source {As.shape[1]}")
            continue
        n = Bs.shape[0]
        ss, sa = src.scale(t), art.scale(dest)
        Bw = Ba[r0:r0 + n]
        where = []
        if dense:
            d_exp = ss * (Bs @ As)
            diff = sa * (Bw @ Aa) - d_exp
            max_abs = float(np.abs(diff).max())
            ref = float(np.linalg.norm(d_exp))
            err = float(np.linalg.norm(diff))
            for name, b0, b1 in row_blocks(dest, Ba.shape[0]):
                lo, hi = max(b0, r0), min(b1, r0 + n)
                if lo < hi:
                    blk = np.abs(diff[lo - r0:hi - r0])
                    if blk.max() > 0:
                        row = int(np.unravel_index(int(blk.argmax()), blk.shape)[0]) + lo
                        where.append(f"{name}:max {blk.max():.3e} @row {row}")
            del d_exp, diff
        else:
            # exact identity, no dense product: diff = U @ V, ||U V||_F^2 = sum((U^T U) * (V V^T))
            U = np.concatenate([sa * Bw, -ss * Bs], axis=1)
            V = np.concatenate([Aa, As], axis=0)
            G = V @ V.T
            ref = float(np.sqrt(max(0.0, ss * ss * float(np.sum((Bs.T @ Bs) * (As @ As.T))))))
            err = float(np.sqrt(max(0.0, float(np.sum((U.T @ U) * G)))))
            max_abs = float("nan")
            for name, b0, b1 in row_blocks(dest, Ba.shape[0]):
                lo, hi = max(b0, r0), min(b1, r0 + n)
                if lo < hi:
                    Ub = U[lo - r0:hi - r0]
                    e = float(np.sqrt(max(0.0, float(np.sum((Ub.T @ Ub) * G)))))
                    if e > rel_tol * ref:
                        where.append(f"{name}:fro {e:.3e}")
        rel = err / ref if ref else err
        report["modules"].append((t, dest, r0, n, ss, sa, max_abs, rel, where))
        if dense:
            report["max_abs"] = max(report["max_abs"], max_abs)
            report["exact"] = report["exact"] and max_abs == 0.0
        report["max_rel"] = max(report["max_rel"], rel)
        if not (rel <= rel_tol):
            fails.append(f"{t} -> {dest}[{r0}:{r0 + n}] rel {rel:.3e} max_abs {max_abs:.3e} {'; '.join(where)}")

    return fails, report


# ---------------------------------------------------------------- negative-control mutations
def _fused(art):
    return sorted(t for t in art.pairs if t.endswith("attn_qkv_gate.weight"))


def neg_swap_q_k(art):
    a = art.clone()
    for t in _fused(a):
        B = a.pairs[t][1]
        q = B[0:KEY_DIM].copy()
        B[0:KEY_DIM] = B[KEY_DIM:2 * KEY_DIM]
        B[KEY_DIM:2 * KEY_DIM] = q
    return a


def neg_alpha_eq_rank_fused(art):
    """Converter that treats the rank-32 sources as alpha == rank (scale 1) instead of 64/32 = 2."""
    a = art.clone()
    for t in _fused(a):
        a.pairs[t][1] *= 0.5
    return a


def neg_alpha_eq_rank_gate_only(art):
    """Same mistake on only the gate half of one layer: must still be localised and caught."""
    a = art.clone()
    t = _fused(a)[0]
    a.pairs[t][1][N_QKV:] *= 0.5
    return a


def neg_alpha_eq_rank_passthrough(art):
    """Rank-32 passthrough module written with effective alpha == rank."""
    a = art.clone()
    a.pairs["blk.0.ssm_out.weight"][1] *= 0.5
    return a


def neg_doubled_alpha_kv(art):
    """What the artifact's description claims ("alpha doubled") on top of the folded factor."""
    a = art.clone()
    a.meta["adapter.lora.alpha"] = 2 * art.alpha
    return a


def neg_transpose_A(art):
    a = art.clone()
    t = _fused(a)[0]
    a.pairs[t][0] = a.pairs[t][0].T.copy()
    return a


def neg_transpose_reshape_A(art):
    """Row/column-major confusion: transpose then reshape back to the original shape."""
    a = art.clone()
    t = _fused(a)[0]
    A = a.pairs[t][0]
    a.pairs[t][0] = A.T.copy().reshape(A.shape)
    return a


def neg_transpose_reshape_B(art):
    a = art.clone()
    t = _fused(a)[0]
    B = a.pairs[t][1]
    a.pairs[t][1] = B.T.copy().reshape(B.shape)
    return a


def _grouped_to_tiled(n_rows, n_groups, per_group, head):
    return np.arange(n_rows).reshape(n_groups, per_group, head).transpose(1, 0, 2).reshape(-1)


def neg_v_head_order(art):
    """Apply the V-head grouped->tiled reorder again to the v and gate rows (wrong head-group order)."""
    a = art.clone()
    idx = _grouped_to_tiled(VALUE_DIM, LIN_N_K_HEADS, LIN_N_V_HEADS // LIN_N_K_HEADS, LIN_HEAD_V)
    for t in _fused(a):
        B = a.pairs[t][1]
        B[2 * KEY_DIM:N_QKV] = B[2 * KEY_DIM:N_QKV][idx]
        B[N_QKV:] = B[N_QKV:][idx]
    return a


def neg_gate_head_order_only(art):
    a = art.clone()
    idx = _grouped_to_tiled(VALUE_DIM, LIN_N_K_HEADS, LIN_N_V_HEADS // LIN_N_K_HEADS, LIN_HEAD_V)
    t = _fused(a)[0]
    B = a.pairs[t][1]
    B[N_QKV:] = B[N_QKV:][idx]
    return a


def neg_full_attn_q_gate_deinterleave(art):
    """Full-attention attn_q holds [q|gate] interleaved per head; write it as [all q | all gate] instead."""
    a = art.clone()
    t = "blk.3.attn_q.weight"
    B = a.pairs[t][1]
    idx = np.arange(B.shape[0]).reshape(FA_N_HEAD, 2, FA_HEAD).transpose(1, 0, 2).reshape(-1)
    a.pairs[t][1] = B[idx]
    return a


def neg_qkv_gate_order_swapped(art):
    """[gate | qkv] instead of [qkv | gate]."""
    a = art.clone()
    for t in _fused(a):
        B = a.pairs[t][1]
        a.pairs[t][1] = np.concatenate([B[N_QKV:], B[:N_QKV]], axis=0)
    return a


def neg_extra_target(art):
    a = art.clone()
    a.pairs["blk.0.attn_qkv.weight"] = [a.pairs["blk.0.attn_qkv_gate.weight"][0][:32].copy(),
                                        a.pairs["blk.0.attn_qkv_gate.weight"][1][:N_QKV, :32].copy()]
    a.names += ["blk.0.attn_qkv.weight.lora_a", "blk.0.attn_qkv.weight.lora_b"]
    a.dtypes.update({n: "F16" for n in a.names[-2:]})
    return a


def neg_missing_target(art):
    a = art.clone()
    t = "blk.39.ffn_up_shexp.weight"
    del a.pairs[t]
    a.names = [n for n in a.names if not n.startswith(t + ".")]
    return a


def neg_duplicate_name(art):
    a = art.clone()
    a.names.append("blk.0.attn_qkv_gate.weight.lora_b")
    return a


def neg_dtype(art):
    a = art.clone()
    a.dtypes["blk.0.attn_qkv_gate.weight.lora_b"] = "F32"
    return a


NEGATIVE_CONTROLS = [
    ("a_swap_q_k_rows", neg_swap_q_k),
    ("b_alpha_eq_rank_fused", neg_alpha_eq_rank_fused),
    ("b_alpha_eq_rank_gate_half_one_layer", neg_alpha_eq_rank_gate_only),
    ("b_alpha_eq_rank_passthrough_ssm_out", neg_alpha_eq_rank_passthrough),
    ("b_alpha_kv_doubled_as_described", neg_doubled_alpha_kv),
    ("c_transpose_A", neg_transpose_A),
    ("c_transpose_reshape_A", neg_transpose_reshape_A),
    ("c_transpose_reshape_B", neg_transpose_reshape_B),
    ("d_v_and_gate_head_group_order", neg_v_head_order),
    ("d_gate_head_group_order_one_layer", neg_gate_head_order_only),
    ("d_full_attn_q_gate_deinterleaved", neg_full_attn_q_gate_deinterleave),
    ("e_gate_before_qkv", neg_qkv_gate_order_swapped),
    ("f_extra_target", neg_extra_target),
    ("f_missing_target", neg_missing_target),
    ("f_duplicate_destination", neg_duplicate_name),
    ("f_wrong_dtype", neg_dtype),
]


def inventory(ad):
    pats = {}
    for n in ad.names:
        key = (re.sub(r"blk\.\d+\.", "blk.N.", n), ad.dtypes[n], ad.shapes[n])
        pats[key] = pats.get(key, 0) + 1
    return sorted(pats.items())


class FusedEquivalence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for path, want in ((SRC, SRC_SHA), (FUSED, FUSED_SHA)):
            got = sha256(path)
            print(f"\n[file] {path}\n       sha256 {got}  size {os.path.getsize(path):,}", flush=True)
            if want and got != want:
                raise AssertionError(f"{path}: sha256 {got} != pinned {want}")
        cls.src = Adapter(SRC)
        cls.art = Adapter(FUSED)
        for label, ad in (("source", cls.src), ("artifact", cls.art)):
            keys = {k: v for k, v in ad.meta.items()
                    if k.startswith("adapter.") or k in ("general.architecture", "general.type")}
            ranks = sorted({B.shape[1] for _, B in ad.pairs.values()})
            print(f"[{label}] tensors {len(ad.names)} targets {len(ad.pairs)} ranks {ranks} meta {keys}")
            for (pat, dt, shp), c in inventory(ad):
                print(f"    {c:3d} x {pat:40s} {dt} ne={list(shp)}")
            if os.environ.get("LORA_VERIFY_DUMP"):
                for n in ad.names:
                    print(f"    T {n} {ad.dtypes[n]} {list(ad.shapes[n])}")
        cls.fails, cls.report = verify(cls.src, cls.art, dense=True)

    # ---- geometry of the source matches the architecture this test assumes
    def test_source_geometry(self):
        s = self.src
        self.assertEqual(s.meta.get("general.architecture"), "qwen4exp")
        rec = [il for il in range(N_LAYER) if is_recurrent(il)]
        full = [il for il in range(N_LAYER) if not is_recurrent(il)]
        self.assertEqual((len(rec), len(full)), (30, 10))
        for il in rec:
            self.assertEqual(s.pairs[f"blk.{il}.attn_qkv.weight"][1].shape[0], N_QKV)
            self.assertEqual(s.pairs[f"blk.{il}.attn_gate.weight"][1].shape[0], N_Z)
            self.assertNotIn(f"blk.{il}.attn_q.weight", s.pairs)
        for il in full:
            self.assertEqual(s.pairs[f"blk.{il}.attn_q.weight"][1].shape[0], FA_N_HEAD * FA_HEAD * 2)
            self.assertEqual(s.pairs[f"blk.{il}.attn_k.weight"][1].shape[0], FA_N_HEAD_KV * FA_HEAD)
            self.assertEqual(s.pairs[f"blk.{il}.attn_v.weight"][1].shape[0], FA_N_HEAD_KV * FA_HEAD)
            self.assertNotIn(f"blk.{il}.attn_qkv.weight", s.pairs)
        for t, (A, B) in s.pairs.items():
            self.assertEqual(A.shape[1], 4096 if re.search(r"(attn_output|ssm_out)", t) else
                             512 if "ffn_down_shexp" in t else N_EMBD, t)

    def test_counts_and_ranks(self):
        n_fused = sum(1 for t in self.src.pairs if re.search(r"\.attn_(qkv|gate)\.weight$", t)) // 2
        self.assertEqual(len(self.art.names), len(self.src.names) - 2 * n_fused)
        for t, (A, B) in self.art.pairs.items():
            want = sum(self.src.pairs[s][1].shape[1] for s, (d, _) in expected_mapping(self.src).items() if d == t)
            self.assertEqual(A.shape[0], want, f"{t}: rank {A.shape[0]}, sources sum to {want}")

    def test_equivalence(self):
        rep = self.report
        print(f"\n[numerics] modules {len(rep['modules'])}  max_abs {rep['max_abs']:.3e}  "
              f"max_rel_fro {rep['max_rel']:.3e}  bit-exact {rep['exact']}")
        fused = [m for m in rep["modules"] if m[1].endswith("attn_qkv_gate.weight")]
        if fused:
            sc = sorted({(round(m[4], 6), round(m[5], 6)) for m in fused})
            print(f"[numerics] fused modules {len(fused)}  (src scale, artifact scale) {sc}")
        self.assertEqual(self.fails, [], "\n".join(self.fails[:20]))

    def test_gram_path_agrees(self):
        f, rep = verify(self.src, self.art, dense=False)
        print(f"\n[numerics/gram] max_rel_fro {rep['max_rel']:.3e} (noise floor of the identity, not an error)")
        self.assertEqual(f, [], "\n".join(f[:20]))
        dense = {m[0]: m[7] for m in self.report["modules"]}
        for m in rep["modules"]:
            self.assertLess(abs(m[7] - dense[m[0]]), 1e-6, m[0])

    def test_negative_controls_dense(self):
        """The dense path must reject too, not only the Gram path (restricted to layers 0 and 3 for time)."""
        only = {t for t in self.src.pairs if layer_of(t) in (0, 3)}
        for name, mut in NEGATIVE_CONTROLS:
            if name in ("a_swap_q_k_rows", "b_alpha_eq_rank_gate_half_one_layer",
                        "c_transpose_reshape_A", "d_v_and_gate_head_group_order",
                        "d_full_attn_q_gate_deinterleaved"):
                f, _ = verify(self.src, mut(self.art), dense=True, only=only)
                print(f"[negative/dense] {name:40s} {'FAILS as required' if f else 'PASSED (check is wrong)'}"
                      f"{'  -- ' + f[0][:110] if f else ''}")
                self.assertTrue(f, f"dense check accepted negative control {name}")

    def test_negative_controls(self):
        passed = []
        for name, mut in NEGATIVE_CONTROLS:
            f, _ = verify(self.src, mut(self.art))
            print(f"[negative] {name:40s} {'FAILS as required' if f else 'PASSED (check is wrong)'}"
                  f"{'  -- ' + f[0][:110] if f else ''}")
            if not f:
                passed.append(name)
        self.assertEqual(passed, [], f"negative controls that the check did not reject: {passed}")

    @unittest.skipUnless(os.path.exists(BASE), "base GGUF not present")
    def test_targets_resolve_in_base(self):
        b = GGUFReader(BASE)
        bt = {t.name: tuple(int(x) for x in t.shape) for t in b.tensors}
        rec = b.fields.get("qwen4exp.attention.recurrent_layers")
        if rec is not None:
            flags = list(rec.contents())[:N_LAYER]
            self.assertEqual(flags, [is_recurrent(i) for i in range(N_LAYER)])
        for t, (A, B) in self.art.pairs.items():
            self.assertIn(t, bt, f"{t} has no base tensor")
            self.assertEqual(bt[t], (A.shape[1], B.shape[0]), t)


if __name__ == "__main__":
    unittest.main()
