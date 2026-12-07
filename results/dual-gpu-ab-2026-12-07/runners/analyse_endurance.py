"""Analyse an endurance2.py JSONL log into the numbers the qualification gates need.

Rewritten 2026-12-07 after independent review (Codex, Mac Air) found that the first version
would have produced authoritative-looking numbers that were not interpretable:

  * default path pointed at endurance2.jsonl, the EXCLUDED 1.07 h run, not endurance_final.jsonl
  * duration was last-minus-first request completion, so a late start or a stall between
    requests disappeared and no run boundary was asserted
  * throughput distributions pooled every workload in a lane (short, code, long-context,
    streaming), and workload percentiles pooled both lanes — a 131072-context IQ4_XS lane
    and a 262144-context GSQ lane in one median
  * failures were included in the token/rate distributions whenever they carried a metric
  * percentiles used nearest-rank, so p50 over an even count was not a median, and a single
    observation could be reported as p95
  * nothing checked that the two lanes were concurrently alive; a lane down for an hour
    still has records before and after
  * `decode_tps` from the producer is completion tokens over total HTTP wall time, which
    includes prefill and queueing. It is an end-to-end rate, not decode speed, and is
    labelled as such here.

Usage:
    analyse_endurance.py [path] [--window START_EPOCH END_EPOCH] [--min-n N]
Default path is the counted qualification ledger.
"""
import collections
import json
import sys

DEFAULT = "/home/joe/.local/state/qwenguard/endurance_final.jsonl"
MIN_PCT_N = 5          # below this, report the values but do not call them percentiles
MAX_GAP_S = 300        # a lane silent longer than this was not continuously serving


def median(vals):
    if not vals:
        return None
    v = sorted(vals)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2.0


def quantile(vals, p):
    """Linear-interpolation quantile. Reported only when n >= MIN_PCT_N."""
    if not vals:
        return None
    v = sorted(vals)
    if len(v) == 1:
        return v[0]
    pos = p * (len(v) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(v) - 1)
    frac = pos - lo
    return v[lo] * (1 - frac) + v[hi] * frac


def fmt(x, nd=1):
    return "n/a" if x is None else f"{x:.{nd}f}"


def parse_args(argv):
    path = DEFAULT
    window = None
    min_n = MIN_PCT_N
    rest = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--window":
            window = (float(argv[i + 1]), float(argv[i + 2]))
            i += 3
            continue
        if a == "--min-n":
            min_n = int(argv[i + 1])
            i += 2
            continue
        rest.append(a)
        i += 1
    if rest:
        path = rest[0]
    return path, window, min_n


def window_from_manifest():
    """Read the declared interval from the frozen manifest so the coverage assertion cannot
    be skipped by simply forgetting --window."""
    import datetime
    p = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/FROZEN_QUALIFICATION_MANIFEST.json"
    try:
        qi = json.load(open(p))["qualification_interval"]
        s, e = qi["started"], qi["ends"]
        parse = lambda t: datetime.datetime.fromisoformat(t).timestamp()
        return (parse(s), parse(e))
    except Exception:
        return None


def main():
    path, window, min_n = parse_args(sys.argv[1:])
    if window is None:
        window = window_from_manifest()

    reqs, tel, ident, unparseable = [], [], [], 0
    for line in open(path):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            unparseable += 1
            continue
        kind = r.get("kind")
        if kind == "req":
            reqs.append(r)
        elif kind == "telemetry":
            tel.append(r)
        elif kind == "identity":
            ident.append(r)

    print("=" * 78)
    print(f"ENDURANCE REPORT — {path}")
    print("=" * 78)
    if unparseable:
        print(f"WARNING: {unparseable} unparseable line(s) skipped")
    if not reqs:
        print("no requests recorded")
        return 1

    # ---- run boundaries -----------------------------------------------------
    reqs.sort(key=lambda r: r["ts"])
    lanes = sorted({r["lane"] for r in reqs})
    first, last = reqs[0]["ts"], reqs[-1]["ts"]
    observed = last - first

    print("\nrun boundaries")
    print(f"  requests                 {len(reqs)}  across {len(lanes)} lane(s): {', '.join(lanes)}")
    print(f"  first request          {first:.1f}")
    print(f"  last request           {last:.1f}")
    print(f"  observed request span  {observed/3600:.2f} h")
    if window:
        want = window[1] - window[0]
        print(f"  declared window        {window[0]:.1f} .. {window[1]:.1f}  ({want/3600:.2f} h)")
        print(f"  window covered         {observed/3600:.2f} / {want/3600:.2f} h "
              f"= {100.0 * observed / want:.1f}%")
        if observed < want * 0.98:
            print("  VERDICT: span is SHORTER than the declared window — do not claim the interval completed")
    else:
        print("  declared window        (not supplied; pass --window START END to assert coverage)")

    # ---- concurrency --------------------------------------------------------
    print("\nconcurrency (was every lane actually serving, throughout?)")
    for lane in lanes:
        ts = [r["ts"] for r in reqs if r["lane"] == lane]
        gaps = [b - a for a, b in zip(ts, ts[1:])]
        big = [g for g in gaps if g > MAX_GAP_S]
        print(f"  {lane:26} n={len(ts):5}  span {ts[0]:.1f}..{ts[-1]:.1f} "
              f"({(ts[-1]-ts[0])/3600:.2f} h)  max gap {max(gaps) if gaps else 0:.0f}s"
              f"  gaps>{MAX_GAP_S}s: {len(big)}")
    if len(lanes) == 2:
        a0, a1 = min(r["ts"] for r in reqs if r["lane"] == lanes[0]), \
                 max(r["ts"] for r in reqs if r["lane"] == lanes[0])
        b0, b1 = min(r["ts"] for r in reqs if r["lane"] == lanes[1]), \
                 max(r["ts"] for r in reqs if r["lane"] == lanes[1])
        overlap = min(a1, b1) - max(a0, b0)
        print(f"  overlap {overlap/3600:.2f} h = {100.0*overlap/max(1e-9, observed):.1f}% of observed span")
        if overlap < observed * 0.95:
            print("  VERDICT: lanes were NOT concurrent for the whole span — per-lane figures are not a paired comparison")
    else:
        print(f"  NOTE: {len(lanes)} lane(s) present; a missing lane cannot be detected from this log alone")

    # ---- outcomes -----------------------------------------------------------
    ok = [r for r in reqs if r.get("ok")]
    fails = [r for r in reqs if not r.get("ok")]
    print(f"\noutcomes")
    print(f"  ok {len(ok)} / {len(reqs)}  ({100.0*len(ok)/len(reqs):.1f}%)   failures {len(fails)}")
    print(f"  requests/hour (all attempts, fleet)  {len(reqs)/(observed/3600):.1f}")
    for lane in lanes:
        n = sum(1 for r in reqs if r["lane"] == lane)
        o = sum(1 for r in reqs if r["lane"] == lane and r.get("ok"))
        lspan = max(r["ts"] for r in reqs if r["lane"] == lane) - min(r["ts"] for r in reqs if r["lane"] == lane)
        print(f"  {lane:26} {o}/{n} ok, {o/(lspan/3600):.1f} ok/hour over its own span")

    # ---- per (lane, workload) ----------------------------------------------
    # Rates are end-to-end: completion tokens over full HTTP wall time, prefill included.
    print("\nper lane x workload  (t/s is END-TO-END completion rate, not isolated decode)")
    print(f"  {'lane':24} {'workload':9} {'n':>5} {'ok':>4} {'fail':>5} "
          f"{'med ct':>7} {'p50 t/s':>8} {'med wall s':>10}")
    groups = collections.defaultdict(list)
    for r in ok:
        groups[(r["lane"], r.get("workload", "?"))].append(r)
    for key in sorted(groups):
        rs = groups[key]
        lane, wl = key
        fail_n = sum(1 for r in fails if r["lane"] == lane and r.get("workload") == wl)
        ct = [r["completion_tokens"] for r in rs if r.get("completion_tokens")]
        tps = [r["decode_tps"] for r in rs if r.get("decode_tps")]
        wall = [r["wall_s"] for r in rs if r.get("wall_s") is not None]
        marker = "" if (len(tps) >= min_n) else "  (n<%d: not a percentile)" % min_n
        print(f"  {lane:24} {wl:9} {len(rs):5} {len(rs):4} {fail_n:5} "
              f"{fmt(median(ct),0):>7} {fmt(median(tps),1):>8} {fmt(median(wall),2):>10}{marker}")

    # ---- failures -----------------------------------------------------------
    print("\nfailures (excluded from all performance distributions above)")
    if not fails:
        print("  none")
    else:
        print("  by lane/workload:", dict(collections.Counter((r["lane"], r.get("workload")) for r in fails)))
        print("  http codes:", dict(collections.Counter(r.get("http") for r in fails)))
        print("  finish:", dict(collections.Counter(r.get("finish") for r in fails)))
        missing = [r for r in fails if r.get("error") is None and r.get("http") in (None, 200)]
        if missing:
            print(f"  WARNING: {len(missing)} failure(s) with no error and no failing http code "
                  f"— check whether 'ok' is being set correctly")
        for r in fails[:8]:
            print(f"    {r['lane'][:20]:20} {str(r.get('workload')):8} http={r.get('http')} "
                  f"fin={r.get('finish')} {str(r.get('error'))[:60]}")

    # ---- field coverage -----------------------------------------------------
    print("\nfield coverage (a missing field is not a zero)")
    for f in ("completion_tokens", "decode_tps", "wall_s", "prompt_tokens", "finish", "http"):
        n = sum(1 for r in reqs if r.get(f) is not None)
        print(f"  {f:18} present {n:5}/{len(reqs)}")

    # ---- resources ----------------------------------------------------------
    if tel:
        mem = [t["mem_avail_gib"] for t in tel if t.get("mem_avail_gib") is not None]
        sw = [t["swap_used_gib"] for t in tel if t.get("swap_used_gib") is not None]
        load = [t["load1"] for t in tel if t.get("load1") is not None]
        print("\nresources (telemetry)")
        print(f"  samples            {len(tel)}")
        if mem:
            print(f"  MemAvailable GiB   min {min(mem):.1f}  med {fmt(median(mem))}  max {max(mem):.1f}")
        if sw:
            print(f"  swap used GiB      min {min(sw):.1f}  med {fmt(median(sw))}  max {max(sw):.1f}  "
                  f"(growth {sw[-1]-sw[0]:+.1f})")
        if load:
            print(f"  load1              min {min(load):.2f}  med {fmt(median(load),2)}  max {max(load):.2f}")
        temps = [float(g["temp_c"]) for t in tel for g in (t.get("gpu") or []) if g.get("temp_c")]
        powers = [float(g["power_w"]) for t in tel for g in (t.get("gpu") or []) if g.get("power_w")]
        if temps:
            print(f"  GPU temp C         max {max(temps):.0f}")
        if powers:
            print(f"  GPU power W        max {max(powers):.0f}")
        print(f"  telemetry per hour {len(tel)/(observed/3600):.1f}  (low coverage hides stalls)")

    print("\nendpoint identity")
    if not ident:
        print("  none recorded — no evidence the lanes served the expected artifacts")
    for i in ident:
        print(f"  {i.get('lane')}: build={i.get('build')} path={str(i.get('alias'))[:70]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
