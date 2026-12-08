#!/usr/bin/env python3
"""Does every tensor this adapter targets exist in this model? Exit 0 only if all do.

Uses the pure-python GGUF header reader (tools/gguf_inspect.py) so preflight needs no numpy.
llama.cpp resolves LoRA targets by exact tensor name and fails the load on a miss, so this is the
same test the runtime applies, without the 6 GB model load.
"""
import argparse
import json
import subprocess
import sys

INSPECT = "/home/joe/LLM-Setup/configs/baselines/BASE-GSQ-001/tools/gguf_inspect.py"


def names(path):
    out = subprocess.run([sys.executable, INSPECT, path, "--tensors", "--json"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f"cannot read {path}: {out.stderr.strip()[:300]}")
    return json.loads(out.stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    model = {t["name"] for t in names(a.model)["tensors"]}
    ad = names(a.adapter)
    targets = sorted({t["name"].rsplit(".lora_", 1)[0] for t in ad["tensors"]
                      if t["name"].endswith((".lora_a", ".lora_b"))})
    missing = [t for t in targets if t not in model]
    alpha = ad["metadata"].get("adapter.lora.alpha")
    ranks = sorted({t["dims"][1] for t in ad["tensors"] if t["name"].endswith("lora_a")})
    if not a.quiet:
        print(f"adapter   {a.adapter.split('/')[-1]}")
        print(f"alpha     {alpha}   rank(s) {ranks}")
        print(f"targets   {len(targets)}  resolve {len(targets) - len(missing)}  missing {len(missing)}")
        for m in missing[:10]:
            print(f"  MISSING {m}")
        if missing:
            print(f"total missing {len(missing)}")
    if missing:
        print(f"REFUSED: {len(missing)} of {len(targets)} targets do not resolve")
        return 1
    if not a.quiet:
        print("OK: every target resolves")
    return 0


if __name__ == "__main__":
    sys.exit(main())
