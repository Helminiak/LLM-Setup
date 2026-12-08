#!/usr/bin/env python3
"""Focused MTP A/B: identical prompts, greedy, fixed completion budget.

Purpose: isolate the effect of speculative decoding depth on generation throughput
without the full correctness suite, whose snapshot() sampling makes it far slower
per case than the requests themselves.

Usage: mtp_bench.py LABEL
"""
import json
import statistics as st
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:18999"
MODEL = "gsq-iq3s-candidate"
MAXTOK = 512

PROMPTS = [
    "Write a Python function that parses fixed-width binary frames with a magic "
    "header, a big-endian uint32 length, and a CRC32 trailer. Explain the layout, "
    "then give the code.",
    "A ledger format has KEY=VALUE records, [SECTION] headers, SUM=+ and COUNT=* "
    "aggregates. Describe precisely how you would validate it and handle duplicates.",
    "Explain how speculative decoding affects inter-token latency versus throughput, "
    "and when a draft depth of three is worse than two.",
]


def one(prompt):
    body = {"model": MODEL, "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0, "top_p": 1.0, "top_k": 1,
            "max_tokens": MAXTOK, "reasoning_effort": "xhigh", "cache_prompt": False}
    req = urllib.request.Request(BASE + "/v1/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=1800) as r:
        d = json.load(r)
    wall = time.monotonic() - t0
    u = d.get("usage", {})
    m = d["choices"][0]["message"]
    ct = u.get("completion_tokens") or 0
    pt = u.get("prompt_tokens") or 0
    tim = u.get("timings") or d.get("timings") or {}
    return dict(wall=round(wall, 2), prompt_tokens=pt, completion_tokens=ct,
                decode_tps=tim.get("predicted_per_second"),
                prefill_tps=tim.get("prompt_per_second"),
                finish=d["choices"][0]["finish_reason"],
                reasoning_chars=len(m.get("reasoning_content") or ""),
                draft_accept=tim.get("draft_n_accepted"), draft_total=tim.get("draft_n"))


def main(label):
    out = []
    for i, p in enumerate(PROMPTS):
        try:
            r = one(p)
        except Exception as e:
            r = dict(error=repr(e)[:200])
        r["prompt_idx"] = i
        out.append(r)
        print(f"  [{i}] {json.dumps(r)[:190]}", flush=True)
    good = [r for r in out if not r.get("error")]
    dec = [r["decode_tps"] for r in good if r.get("decode_tps")]
    rec = dict(label=label, ts=round(time.time(), 1), runs=out,
               decode_median=round(st.median(dec), 2) if dec else None,
               wall_total=round(sum(r["wall"] for r in good), 2),
               ct_total=sum(r["completion_tokens"] for r in good))
    print(f"SUMMARY {json.dumps({k: v for k, v in rec.items() if k != 'runs'})}")
    path = f"/home/joe/models/gsq-iq3/mtp-{label}.json"
    json.dump(rec, open(path, "w"), indent=1)
    print(f"saved {path}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "unnamed")
