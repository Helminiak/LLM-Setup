"""Analyse an endurance2.py JSONL log into the numbers the qualification gates need.

Usage: python3 analyse_endurance.py [path]
"""
import collections
import json
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "/home/joe/.local/state/qwenguard/endurance2.jsonl"

reqs, tel, ident, other = [], [], [], []
for line in open(path):
    try:
        r = json.loads(line)
    except Exception:
        other.append("unparseable line")
        continue
    {"req": reqs, "telemetry": tel, "identity": ident}.get(r.get("kind"), other).append(r)


def pct(a, b):
    return f"{100.0 * a / b:.1f}%" if b else "n/a"


def q(vals, p):
    if not vals:
        return None
    vals = sorted(vals)
    return vals[min(len(vals) - 1, int(p * (len(vals) - 1) + 0.5))]


print("=" * 72)
print(f"ENDURANCE REPORT — {path}")
print("=" * 72)
if not reqs:
    print("no requests recorded")
    raise SystemExit(1)

span = reqs[-1]["ts"] - reqs[0]["ts"]
print(f"duration           {span/3600:.2f} h   ({len(reqs)} requests)")
print(f"throughput         {len(reqs)/(span/3600):.1f} requests/hour")

by_lane = collections.defaultdict(list)
for r in reqs:
    by_lane[r["lane"]].append(r)

print("\nper lane")
print(f"{'lane':26} {'reqs':>6} {'ok':>6} {'ok%':>7} {'med ct':>7} {'med t/s':>8}")
for lane, rs in sorted(by_lane.items()):
    ok = sum(1 for r in rs if r.get("ok"))
    ct = [r["completion_tokens"] for r in rs if r.get("completion_tokens")]
    tps = [r["decode_tps"] for r in rs if r.get("decode_tps")]
    print(f"{lane:26} {len(rs):6} {ok:6} {pct(ok,len(rs)):>7} {str(q(ct,0.5)):>7} {str(q(tps,0.5)):>8}")

print("\nby workload")
print(f"{'workload':12} {'reqs':>6} {'ok':>6} {'ok%':>7} {'p50 ct':>7} {'p95 ct':>7}")
for wl, rs in sorted(collections.Counter(r["workload"] for r in reqs).items()):
    sub = [r for r in reqs if r["workload"] == wl]
    ok = sum(1 for r in sub if r.get("ok"))
    ct = [r["completion_tokens"] for r in sub if r.get("completion_tokens")]
    print(f"{wl:12} {len(sub):6} {ok:6} {pct(ok,len(sub)):>7} {str(q(ct,0.5)):>7} {str(q(ct,0.95)):>7}")

print("\nfailures")
fails = [r for r in reqs if not r.get("ok")]
if not fails:
    print("  none")
else:
    print("  http codes:", dict(collections.Counter(r.get("http") for r in fails)))
    print("  finish:", dict(collections.Counter(r.get("finish") for r in fails)))
    for r in fails[:8]:
        print(f"    {r['lane'][:20]:20} {r['workload']:8} http={r.get('http')} "
              f"fin={r.get('finish')} {str(r.get('error'))[:60]}")

if tel:
    mem = [t["mem_avail_gib"] for t in tel if t.get("mem_avail_gib") is not None]
    sw = [t["swap_used_gib"] for t in tel if t.get("swap_used_gib") is not None]
    load = [t["load1"] for t in tel if t.get("load1") is not None]
    print("\nresources (telemetry)")
    print(f"  samples            {len(tel)}")
    if mem:
        print(f"  MemAvailable GiB   min {min(mem):.1f}  med {q(mem,0.5):.1f}  max {max(mem):.1f}")
    if sw:
        print(f"  swap used GiB      min {min(sw):.1f}  med {q(sw,0.5):.1f}  max {max(sw):.1f}  "
              f"(growth {sw[-1]-sw[0]:+.1f})")
    if load:
        print(f"  load1              min {min(load):.2f}  med {q(load,0.5):.2f}  max {max(load):.2f}")
    temps = [float(g["temp_c"]) for t in tel for g in t.get("gpu", []) if g.get("temp_c")]
    powers = [float(g["power_w"]) for t in tel for g in t.get("gpu", []) if g.get("power_w")]
    if temps:
        print(f"  GPU temp C         max {max(temps):.0f}")
    if powers:
        print(f"  GPU power W        max {max(powers):.0f}")

print("\nendpoint identity")
for i in ident:
    print(f"  {i.get('lane')}: build={i.get('build')} path={str(i.get('alias'))[:60]}")
if other:
    print("\nother records:", collections.Counter(str(o)[:40] for o in other))
