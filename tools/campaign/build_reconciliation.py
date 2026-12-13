#!/usr/bin/env python3
"""Build a replayable task-level reconciliation for all eight configurations.

For every (configuration, task) it records the record that was selected, that record's measurements, and
every OTHER source file that also contains the same task id (the superseded candidates). Anyone can then
re-derive the scorecard aggregates from this file alone, and can check that the selection rule was applied
consistently.

Reads archived result files only. No model is queried, nothing is re-run.
"""
import glob
import json
import os

EXP = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/experiments"
SUITE = "/home/joe/LLM-Setup/tools/campaign/suites/qual-expanded-v4.jsonl"
OUT = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/RECONCILIATION.jsonl"

# precedence, lowest to highest: first pass, general block, authored of-block, block2, gate-retest
CFG = {
    "stock-iq4xs":         {"firstpass": "stock-iq4xs-20261212T155603.json", "gen": "gb-stock*", "of": "ofb-stock*", "b2": "b2-stock*", "gate": "gt-stock*"},
    "prod-gsq-iq3s":       {"firstpass": "prod-gsq-iq3s-20261212T155751.json", "gen": "gb-prod-gsq*", "of": "ofb-prod-gsq*", "b2": "b2-prod-gsq*", "gate": "gt-prod-gsq*"},
    "prod-basalt":         {"firstpass": "prod-basalt-20261212T164445.json", "gen": "gb-prod-basalt*", "of": "ofb-prod-basalt*", "b2": "b2-prod-basalt*", "gate": "gt-prod-basalt*"},
    "cand-fused-pihermes": {"firstpass": "cand-fused-pihermes-20261212T160139.json", "gen": "gb-fused*", "of": "ob-fused*", "b2": "b2-fused*", "gate": "gt-fused*"},
    "cand-mtppatched-v3":  {"firstpass": "cand-mtppatched-v3-20261212T161849.json", "gen": "gb-mtppatched*", "of": "ob-mtppatched*", "b2": "b2-mtppatched*", "gate": "gt-mtppatched*"},
    "cand-freehand":       {"firstpass": "cand-freehand-20261212T161305.json", "gen": "gb-freehand*", "of": "ob-freehand*", "b2": "b2-freehand*", "gate": "gt-freehand*"},
    "worker-freehand-low": {"firstpass": "worker-freehand-low-20261212T163412.json", "gen": "gb-worker-fh*", "of": "ob-worker-fh*", "b2": "b2-worker-fh*", "gate": "gt-worker-fh*"},
    "worker-patched-low":  {"firstpass": "worker-patched-low-20261212T163538.json", "gen": "gb-worker-p*", "of": "ob-worker-p*", "b2": "b2-worker-p*", "gate": "gt-worker-p*"},
}
RANK = ["firstpass", "gen", "of", "b2", "gate"]
GATE = ["of08", "of09", "of11", "g07", "g08"]


def newest(pat):
    hits = sorted(glob.glob(os.path.join(EXP, pat)), key=os.path.getmtime)
    return os.path.basename(hits[-1]) if hits else None


def main():
    ids = [json.loads(l)["id"] for l in open(SUITE) if l.strip()]
    assert len(ids) == 122 and len(set(ids)) == 122
    cache = {}

    def rows(fname):
        if fname not in cache:
            cache[fname] = {r["id"]: r for r in json.load(open(os.path.join(EXP, fname)))["rows"]}
        return cache[fname]

    out = open(OUT, "w")
    n = 0
    for cfg, srcs in CFG.items():
        candidates = {}
        resolved = {k: (v if k == "firstpass" else newest(v)) for k, v in srcs.items()}
        assert all(resolved.values()), (cfg, resolved)
        for level in RANK:
            for tid, rec in rows(resolved[level]).items():
                if tid in ids:
                    candidates.setdefault(tid, []).append((level, resolved[level], rec))
        assert set(candidates) == set(ids), (cfg, len(candidates))
        for tid in ids:
            cands = candidates[tid]
            # highest-ranked level wins; the gate-retest is the uniform budget for gate tasks
            top = max(RANK.index(c[0]) for c in cands)
            chosen = [c for c in cands if RANK.index(c[0]) == top][-1]
            level, fname, rec = chosen
            assert not (level != "gate" and tid in GATE and any(c[0] == "gate" for c in cands)), tid
            out.write(json.dumps({
                "config": cfg, "task": tid, "level": level, "source": fname,
                "grader_accepted": bool(rec.get("accepted")),
                "accepted": bool(rec.get("accepted")) and not (rec.get("truncated") or False),
                "wall_ms": rec.get("wall_ms") or 0,
                "completion_tokens": rec.get("completion_tokens") or 0,
                "truncated": bool(rec.get("truncated")),
                "superseded": [{"level": l, "source": f, "grader_accepted": bool(r.get("accepted")),
                                "accepted": bool(r.get("accepted")) and not (r.get("truncated") or False),
                                "wall_ms": r.get("wall_ms") or 0,
                                "completion_tokens": r.get("completion_tokens") or 0,
                                "truncated": bool(r.get("truncated"))}
                               for l, f, r in cands if (l, f) != (level, fname)],
            }, sort_keys=True) + "\n")
            n += 1
    out.close()
    print("wrote %s: %d rows (%d configurations x 122 tasks)" % (OUT, n, len(CFG)))
    per = {}
    for line in open(OUT):
        r = json.loads(line)
        per[r["config"]] = per.get(r["config"], 0) + 1
    assert all(v == 122 for v in per.values()), per
    print("per-configuration rows:", per)


if __name__ == "__main__":
    main()
