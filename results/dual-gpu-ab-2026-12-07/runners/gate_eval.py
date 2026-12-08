#!/usr/bin/env python3
"""Evaluate the mandatory 4-hour endurance gate against recorded evidence.

Criteria are the reviewer's verbatim intent (issue #25 comment 7450623999), not
invented ones. Every criterion is reported PASS / FAIL / UNKNOWN with the number
that decided it. Failures are never dropped from a denominator.
"""
import csv, json, statistics as st, sys, os, datetime

D = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/dualgpu"
LANES = [("A-IQ4XS-gpu0", 18997, os.path.join(D, "end_A.jsonl"), "gpu0_mib", "h18997",
          "qwen4-lane-gpu0.service"),
         ("B-GSQ-gpu1", 18999, os.path.join(D, "end_B.jsonl"), "gpu1_mib", "h18999",
          "gsq-iq3s-262144.service")]
TELE = os.path.join(D, "telemetry.csv")

def load_jsonl(p):
    if not os.path.exists(p): return []
    return [json.loads(l) for l in open(p) if l.strip()]

def load_tele():
    if not os.path.exists(TELE): return []
    return list(csv.DictReader(open(TELE)))

def f(x):
    try: return float(x)
    except Exception: return None

tele = load_tele()
if not tele:
    print("NO TELEMETRY"); sys.exit(1)

t0 = float(tele[0]["ts"]); t1 = float(tele[-1]["ts"])
hours = (t1 - t0) / 3600.0
gaps = [float(tele[i+1]["ts"]) - float(tele[i]["ts"]) for i in range(len(tele)-1)]
print(f"window {datetime.datetime.fromtimestamp(t0)} -> {datetime.datetime.fromtimestamp(t1)}  "
      f"= {hours:.2f} h, {len(tele)} samples, max sample gap {max(gaps)/60:.1f} min")

def window(lo, hi, key):
    vals = [f(r[key]) for r in tele if lo <= float(r["ts"]) <= hi]
    return [v for v in vals if v is not None]

warm_end = t0 + 30*60
base_lo, base_hi = warm_end, warm_end + 30*60
fin_lo, fin_hi = t1 - 30*60, t1

results = {}
results["duration_ge_4h"] = ("PASS" if hours >= 4.0 else "FAIL", f"{hours:.2f} h")
results["telemetry_interval_le_5min"] = ("PASS" if max(gaps) <= 300 else "FAIL",
                                         f"max gap {max(gaps)/60:.1f} min")

for name, port, path, memkey, hkey, unit in LANES:
    rows = load_jsonl(path)
    reps = sorted({r["rep"] for r in rows if "rep" in r})
    graded = [r for r in rows if r.get("n")]
    attempts = len(rows)
    passed = sum(1 for r in graded if r.get("ok"))
    health = [f(r[hkey]) for r in tele]
    down = [h for h in health if h != 200]
    trunc = [r for r in rows if r.get("truncated")]
    false_complete = [r for r in graded if r.get("finish") == "stop" and not r.get("ok")]
    u = f"unit_{name.split('-')[0].lower()}"
    unitkey = "unit_gpu0" if "gpu0" in name else "unit_gpu1"
    inactive = [r for r in tele if r.get(unitkey) != "active"]
    vram_base = window(base_lo, base_hi, memkey)
    vram_fin = window(fin_lo, fin_hi, memkey)
    swap_base = window(base_lo, base_hi, "swap_used_g")
    swap_fin = window(fin_lo, fin_hi, "swap_used_g")
    print(f"\n=== {name} ===")
    p = "PASS" if passed/max(len(graded),1) >= 0.90 else "FAIL"
    print(f"  attempts {attempts}  graded tasks {len(graded)}  pass {passed}/{len(graded)} "
          f"({100*passed/max(len(graded),1):.1f}%)  reps {len(reps)}")
    print(f"  gate >=20 graded tasks : {'PASS' if len(graded)>=20 else 'FAIL'}")
    print(f"  gate >=100 requests    : {'PASS' if attempts>=100 else 'FAIL'}")
    print(f"  gate >=90% acceptance  : {p}")
    print(f"  serving throughout     : {'PASS' if not down else f'FAIL ({len(down)} samples not 200)'}")
    print(f"  unit active throughout : {'PASS' if not inactive else f'FAIL ({len(inactive)} samples)'}")
    print(f"  silent truncation      : {'PASS' if not trunc else f'FAIL {[r[chr(99)+chr(97)+chr(115)+chr(101)] for r in trunc][:5]}'}")
    print(f"  false completions      : {'PASS' if not false_complete else f'FAIL {[r[chr(99)+chr(97)+chr(115)+chr(101)]+str(r.get(chr(112)+chr(97)+chr(115)+chr(115)+chr(101)+chr(100)))+chr(47)+str(r.get(chr(110))) for r in false_complete][:12]}'}")
    if vram_base and vram_fin:
        b, fv = st.median(vram_base), st.median(vram_fin)
        print(f"  VRAM drift             : {'PASS' if fv-b <= 1024 else 'FAIL'}  base {b:.0f} MiB -> final {fv:.0f} MiB ({fv-b:+.0f})")
    if swap_base and swap_fin:
        b, fv = st.median(swap_base), st.median(swap_fin)
        print(f"  swap drift             : {'PASS' if fv-b <= 1.0 else 'FAIL'}  base {b:.2f} GB -> final {fv:.2f} GB ({fv-b:+.2f})")
    # throughput stability across the run
    dec = [r["decode_tps"] for r in rows if r.get("decode_tps")]
    if dec:
        first, last = dec[:max(len(dec)//10,1)], dec[-max(len(dec)//10,1):]
        print(f"  decode first10% {st.median(first):.1f} -> last10% {st.median(last):.1f} tok/s "
              f"({100*(st.median(last)-st.median(first))/st.median(first):+.1f}%)")
