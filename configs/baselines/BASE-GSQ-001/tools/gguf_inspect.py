#!/usr/bin/env python3
"""Dump GGUF metadata and tensor inventory for a LoRA/adapter or model file.

Written for the adapter-compatibility work: deciding whether an adapter can be applied to
Qwen4-35B-A3B requires its base architecture, tensor names (which modules it targets), rank
and alpha — not the publisher's prose.

GGUF v3 value types: 0 u8, 1 i8, 2 u16, 3 i16, 4 u32, 5 i32, 6 f32, 7 bool, 8 string,
9 array, 10 u64, 11 i64, 12 f64.

Array handling matters: an earlier version of this reader skipped the tail of arrays longer
than four elements, which desynchronised the stream and produced nonsense type ids. Every
element is consumed here.

Usage: gguf_inspect.py FILE [--tensors] [--json]
"""
import json
import struct
import sys

SCALARS = {0: ("<B", 1), 1: ("<b", 1), 2: ("<H", 2), 3: ("<h", 2), 4: ("<I", 4), 5: ("<i", 4),
           6: ("<f", 4), 7: ("<?", 1), 10: ("<Q", 8), 11: ("<q", 8), 12: ("<d", 8)}


class Reader:
    def __init__(self, f):
        self.f = f

    def read(self, n):
        b = self.f.read(n)
        if len(b) != n:
            raise EOFError(f"wanted {n} bytes, got {len(b)}")
        return b

    def u32(self):
        return struct.unpack("<I", self.read(4))[0]

    def u64(self):
        return struct.unpack("<Q", self.read(8))[0]

    def string(self):
        n = self.u64()
        return self.read(n).decode("utf-8", "replace")

    def value(self, t):
        if t == 8:
            return self.string()
        if t == 9:
            et = self.u32()
            n = self.u64()
            vals = [self.value(et) for _ in range(n)]
            return {"__array__": True, "elem_type": et, "count": n,
                    "items": vals if n <= 8 else vals[:8],
                    "truncated": max(0, n - 8)}
        if t in SCALARS:
            fmt, size = SCALARS[t]
            return struct.unpack(fmt, self.read(size))[0]
        raise ValueError(f"unknown gguf type id {t}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    show_tensors = "--tensors" in sys.argv
    as_json = "--json" in sys.argv

    with open(path, "rb") as f:
        r = Reader(f)
        magic = r.read(4)
        if magic != b"GGUF":
            print(f"not a GGUF file: magic={magic!r}")
            return 1
        version = r.u32()
        n_tensors = r.u64()
        n_kv = r.u64()
        kv = {}
        for _ in range(n_kv):
            key = r.string()
            t = r.u32()
            kv[key] = r.value(t)

        tensors = []
        for _ in range(n_tensors):
            name = r.string()
            n_dims = r.u32()
            dims = [r.u64() for _ in range(n_dims)]
            ttype = r.u32()
            offset = r.u64()
            tensors.append({"name": name, "dims": dims, "type": ttype, "offset": offset})

    out = {"file": path, "gguf_version": version, "n_tensors": n_tensors,
           "n_kv": n_kv, "metadata": kv}
    if show_tensors:
        out["tensors"] = tensors

    if as_json:
        print(json.dumps(out, indent=1, default=str))
        return 0

    print(f"file            {path}")
    print(f"gguf version    {version}   tensors {n_tensors}   kv {n_kv}")
    print("\nmetadata")
    for k in sorted(kv):
        v = kv[k]
        if isinstance(v, dict) and v.get("__array__"):
            shown = v["items"] if not v["truncated"] else v["items"][:4]
            print(f"  {k:46} array[{v['count']}] {shown}{' …' if v['truncated'] else ''}")
        else:
            s = str(v)
            print(f"  {k:46} {s[:120]}{'…' if len(s) > 120 else ''}")

    if show_tensors:
        print(f"\ntensors ({n_tensors})")
        for t in tensors:
            print(f"  {t['name']:64} {str(t['dims']):24} type={t['type']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
