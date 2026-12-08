#!/usr/bin/env python3
"""Compute every numeric table for the final deliverable from recorded evidence.
No number in the report is hand-typed; this script is the source of each one.
"""
import csv, glob, json, os, statistics as st, collections

D = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/dualgpu"

def jl(p):
    if not os.path.exists(p): return []
    return [json.loads(l) for l in open(p) if l.strip()]

def summarize(rows, label):
    graded = [r for r in rows if r.get("n")]
    ok = sum(1 for r in graded if r.get("ok"))
    ct = sum(r.get("completion_tokens") or 0 for r in graded)
    pt = sum(r.get("prompt_tokens") or 0 for r in graded)
    wall = sum(r.get("wall_s") or 0 for r in graded)
    dec = [r["decode_tps"] for r in graded if r.get("decode_tps")]
    pre = [r["prefill_tps"] for r in graded if r.get("prefill_tps")]
    ttft = [r["ttft_ms"] for r in graded if r.get("ttft_ms")]
    trunc = [r for r in graded if r.get("truncated")]
    fc = [r for r in graded if r.get("finish") in ("stop", "tool_calls") and not r.get("ok")]
    return {
        "label": label, "cases": len(graded), "passed": ok,
        "pass_pct": round(100 * ok / max(len(graded), 1), 2),
        "prompt_tokens": pt, "completion_tokens": ct, "wall_s": round(wall, 1),
        "decode_median": round(st.median(dec), 1) if dec else None,
        "prefill_median": round(st.median(pre), 1) if pre else None,
        "ttft_median_ms": round(st.median(ttft), 0) if ttft else None,
        "tasks_per_hour": round(ok / wall * 3600, 1) if wall else None,
        "tokens_per_accepted": round(ct / ok, 0) if ok else None,
        "truncations": len(trunc), "false_completions": len(fc),
        "trunc_cases": sorted({r["case"] for r in trunc}),
        "fail_cases": sorted({r["case"] for r in graded if not r.get("ok")}),
    }

print("### Frozen 17-case suite\n")
for name, p in (("AB: A IQ4_XS GPU0", "ab_A_gpu0.jsonl"), ("AB: B GSQ GPU1", "ab_B_gpu1.jsonl"),
                ("CROSS: A on GPU1 x4", "cross_A_on_gpu1.jsonl"), ("CROSS: B on GPU0 x8", "cross_B_on_gpu0.jsonl"),
                ("ENDURANCE A GPU0", "end_A.jsonl"), ("ENDURANCE B GPU1", "end_B.jsonl")):
    s = summarize(jl(os.path.join(D, p)), name)
    print(json.dumps(s))
    print()

print("### Per-case pass matrix (endurance)\n")
ea, eb = jl(os.path.join(D, "end_A.jsonl")), jl(os.path.join(D, "end_B.jsonl"))
def matrix(rows):
    m = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        if not r.get("n"): continue
        m[r["case"]][1] += 1
        if r.get("ok"): m[r["case"]][0] += 1
    return m
ma, mb = matrix(ea), matrix(eb)
print(f"{'case':24}{'A':>10}{'B':>10}")
for c in sorted(set(ma) | set(mb)):
    a = f"{ma[c][0]}/{ma[c][1]}" if c in ma else "-"
    b = f"{mb[c][0]}/{mb[c][1]}" if c in mb else "-"
    print(f"{c:24}{a:>10}{b:>10}")

print("\n### Real-world block\n")
for name, p in (("RW A", "realworld_A.jsonl"), ("RW B", "realworld_B.jsonl")):
    rows = jl(os.path.join(D, p))
    if not rows: print(name, "missing"); continue
    ok = sum(1 for r in rows if r.get("ok"))
    pas = sum(r["passed"] for r in rows); tot = sum(r["n"] for r in rows)
    ct = sum(r.get("completion_tokens") or 0 for r in rows)
    wall = sum(r.get("wall_s") or 0 for r in rows)
    dec = [r["decode_tps"] for r in rows if r.get("decode_tps")]
    print(json.dumps({"label": name, "cases": len(rows), "passed": ok,
                      "assertions": f"{pas}/{tot}", "completion_tokens": ct,
                      "wall_s": round(wall, 1), "decode_median": round(st.median(dec), 1) if dec else None,
                      "fail": sorted({r["case"] for r in rows if not r.get("ok")})}))

print("\n### UTF-8 / speculation-integrity block\n")
for name, p in (("UTF8 A", "utf8_A.jsonl"), ("UTF8 B", "utf8_B.jsonl")):
    rows = jl(os.path.join(D, p))
    if not rows: print(name, "missing"); continue
    print(json.dumps({"label": name,
                      "detail": [{r["case"]: (r.get("ok"), r.get("grade_error"))} for r in rows]}))

print("\n### Context capacity probe\n")
for p in ("ctx_capacity.jsonl",):
    rows = jl(os.path.join(D, p))
    for r in rows: print(json.dumps(r))

print("\n### Telemetry\n")
tp = os.path.join(D, "telemetry.csv")
if os.path.exists(tp):
    t = list(csv.DictReader(open(tp)))
    f = lambda x: float(x) if x not in ("", None) else None
    t0, t1 = f(t[0]["ts"]), f(t[-1]["ts"])
    print(f"samples {len(t)} window {(t1-t0)/3600:.2f} h")
    gaps = [f(t[i+1]["ts"]) - f(t[i]["ts"]) for i in range(len(t)-1)]
    print(f"max gap {max(gaps)/60:.1f} min")
    for k in ("gpu0_mib","gpu1_mib","swap_used_g","mem_avail_g"):
        vals = [f(r[k]) for r in t if f(r[k]) is not None]
        if vals: print(f"  {k}: min {min(vals):.0f} median {st.median(vals):.0f} max {max(vals):.0f}")
    for k in ("gpu0_temp","gpu1_temp","gpu0_w","gpu1_w"):
        vals = [f(r[k]) for r in t if f(r[k]) is not None]
        if vals: print(f"  {k}: median {st.median(vals):.1f} max {max(vals):.1f}")
    for k in ("h18997","h18999"):
        print(f"  {k}: non-200 samples {sum(1 for r in t if r[k]!='200')}")
    for k in ("unit_gpu0","unit_gpu1"):
        print(f"  {k}: non-active samples {sum(1 for r in t if r[k]!='active')}")
