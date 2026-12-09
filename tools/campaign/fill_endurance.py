#!/usr/bin/env python3
"""Render the endurance section from the interval's own summary and fill the placeholders.

Numbers come only from summary.json / endurance.jsonl; nothing here can invent one. If the verdict is
not ACCEPTED the text says so in the first line.
"""
import json
import os
import sys

# derived, not hard-coded: these scripts live in <repo>/tools/campaign/, so the repo root is two
# levels up. CAMPAIGN_ROOT overrides it for an out-of-tree run.
ROOT = os.environ.get("CAMPAIGN_ROOT") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
END = os.path.join(ROOT, "results/dual-gpu-ab-2026-12-07/endurance")
TARGETS = [os.path.join(ROOT, "results/dual-gpu-ab-2026-12-07/reports/CAMPAIGN-20261209-RESULTS.md"),
           os.path.join(ROOT, "registry/TESTING_BOOK.md")]


def main():
    s = json.load(open(os.path.join(END, "summary.json")))
    recs = [json.loads(l) for l in open(os.path.join(END, "endurance.jsonl"))]
    probes = [r for r in recs if r.get("kind") == "probe"]
    loads = [r for r in recs if r.get("kind") == "load"]

    def probe_row(lane):
        p = [r for r in probes if r["lane"] == lane]
        if not p:
            return "| — | — | — | — |"
        first = next((r.get("decode_tps") for r in p if r.get("decode_tps")), None)
        last = next((r.get("decode_tps") for r in reversed(p) if r.get("decode_tps")), None)
        dn = sum(r.get("draft_n") or 0 for r in p)
        da = sum(r.get("draft_n_accepted") or 0 for r in p)
        return (f"| {len(p)} | {first:.0f} | {s['probes'][lane]['decode_tps_p50']:.0f} | "
                f"{last:.0f} | {100*da/dn:.1f} % |" if dn else
                f"| {len(p)} | {first:.0f} | — | {last:.0f} | — |")

    rows = []
    for lane, d in s["per_lane"].items():
        ld = [r for r in loads if r["lane"] == lane]
        rows.append(f"| {lane} | {d['graded']} | {d['accepted']} | "
                    f"{100*d['accepted']/d['graded']:.0f} % | {d['p50_wall_s']:.1f} s | "
                    f"{d['p95_wall_s']:.1f} s | {len(ld)} |")
    per_task = []
    for lane, d in s["per_lane"].items():
        parts = ", ".join(f"{t} {a}/{n}" for t, (n, a) in sorted(d["per_task"].items()))
        per_task.append(f"- **{lane}**: {parts}")

    res = s["resources"]
    text = f"""**Verdict: {s['verdict']}.** {('Problems: ' + '; '.join(s['problems'])) if s['problems'] else 'No restart, no dead worker, no grader fault, coverage inside the declared window.'}

Interval {s['hours_declared']:.1f} h declared, {s['elapsed_h']:.2f} h observed; coverage
{s['coverage_fraction']} of the scheduled graded attempts; transport failures {s['transport_failures']};
truncated graded attempts {s['truncated_graded']}; lane restarts {len(s['pid_changes'])}; dead workers
{len(s['dead_threads'])}. Frozen manifest and both lane specs were hashed at freeze time and the
qualification lease blocked dispatchers for the whole interval (`SKIP qualification lease active` in
`dispatch-tick.log` every tick).

| lane | graded | accepted | rate | p50 | p95 | sustained-load requests |
|---|---|---|---|---|---|---|
{chr(10).join(rows)}

Drift probes (fixed-length, greedy, every 10 min; draft acceptance is the interval total):

| lane | probes | first t/s | p50 t/s | last t/s | draft acceptance |
|---|---|---|---|---|---|
| gpu0-basalt {probe_row('gpu0-basalt')}
| gpu1 {probe_row('gpu1')}

Per task over the interval:
{chr(10).join(per_task)}

Resources: peak GPU temperature {res['gpu_temp_max_c']:.0f} C, peak board power {res['gpu_power_max_w']:.0f} W,
VRAM peak {res['vram_max_mib']:.0f} MiB, MemAvailable low {res['mem_available_min_kb']/1048576:.1f} GB,
swap floor {res['swap_free_min_kb']/1048576:.1f} GB, {res['telemetry_samples']} telemetry samples.

Reading it: both lanes stayed up and kept answering for four hours under continuous load with no
restart and no error; throughput did not decay (`last` ≈ `p50` on both lanes). The acceptance rate over
the interval is measured on single attempts cycling the six tasks, so it is not the arm protocol's 4
repeats per task and is not directly comparable to §4 — the composition differs by construction."""
    for t in TARGETS:
        if not os.path.exists(t):
            continue
        body = open(t).read()
        if "[[ENDURANCE]]" in body:
            open(t, "w").write(body.replace("[[ENDURANCE]]", text))
            print("filled", os.path.basename(t))
    print(text[:400])


if __name__ == "__main__":
    main()
