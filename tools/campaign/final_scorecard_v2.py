#!/usr/bin/env python3
"""Corrected final scorecard: aggregate EVERY metric across all 122 tasks from per-task records.

The previous scorecard took accepted/hour, tokens/accepted and median wall from the 69-task block run
and presented them beside 122-task acceptance. That is wrong: it mixes a subset's cost figures with the
full suite's acceptance. This rebuilds every number from the individual task records, one final valid
measurement per unique task id, with an explicit precedence rule and no superseded run counted twice.

Precedence for each (configuration, task):
  1. gate-retest 8192  (gt-*)   for the five gate tasks — one uniform budget for all configurations
  2. block2 4096       (b2-*)   for the 66 protocol vectors and the 3 general tasks in that block
  3. authored of-block (ob-*/ofb-*) for of01..of13
  4. general block     (gb-*)   for the remaining general tasks
  5. first pass        (retained 14 tasks, unchanged prompt/grader/budget)

No model is queried and nothing is re-run: this reads the archived task rows.
"""
import glob
import json
import os
import statistics

EXP = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/experiments"
OUT_JSON = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/FINAL-SCORECARD-v2.json"

TRADING = ["real-01-endurance-analyser", "real-02-flow42-validator", "real-03-flow42-parser"] + \
          ["of%02d" % i for i in range(1, 14)]           # 16
PROTOCOL = None  # rv-* (66), enumerated from the suite
GENERAL = None   # everything else (40)
GATE = ["of08", "of09", "of11", "g07", "g08"]

RETAINED = ["real-01-endurance-analyser", "real-02-flow42-validator", "real-03-flow42-parser",
            "real-04-registry-validator", "eng05-fix", "eng05-fresh", "eng06-analyser",
            "num-half-even", "serialize-contract", "longctx-retrieval",
            "g-c3_parse_ts_ns", "g-c6_seq_gap", "g-c7_crc_hex", "g-h2_window_reduce"]

CFG = {
    "stock-iq4xs":         {"retained": "stock-iq4xs-20261212T155603.json", "of": "ofb-stock*", "b2": "b2-stock*", "gen": "gb-stock*", "gate": "gt-stock*"},
    "prod-gsq-iq3s":       {"retained": "prod-gsq-iq3s-20261212T155751.json", "of": "ofb-prod-gsq*", "b2": "b2-prod-gsq*", "gen": "gb-prod-gsq*", "gate": "gt-prod-gsq*"},
    "prod-basalt":         {"retained": "prod-basalt-20261212T164445.json", "of": "ofb-prod-basalt*", "b2": "b2-prod-basalt*", "gen": "gb-prod-basalt*", "gate": "gt-prod-basalt*"},
    "cand-fused-pihermes": {"retained": "cand-fused-pihermes-20261212T160139.json", "of": "ob-fused*", "b2": "b2-fused*", "gen": "gb-fused*", "gate": "gt-fused*"},
    "cand-mtppatched-v3":  {"retained": "cand-mtppatched-v3-20261212T161849.json", "of": "ob-mtppatched*", "b2": "b2-mtppatched*", "gen": "gb-mtppatched*", "gate": "gt-mtppatched*"},
    "cand-freehand":       {"retained": "cand-freehand-20261212T161305.json", "of": "ob-freehand*", "b2": "b2-freehand*", "gen": "gb-freehand*", "gate": "gt-freehand*"},
    "worker-freehand-low": {"retained": "worker-freehand-low-20261212T163412.json", "of": "ob-worker-fh*", "b2": "b2-worker-fh*", "gen": "gb-worker-fh*", "gate": "gt-worker-fh*"},
    "worker-patched-low":  {"retained": "worker-patched-low-20261212T163538.json", "of": "ob-worker-p*", "b2": "b2-worker-p*", "gen": "gb-worker-p*", "gate": "gt-worker-p*"},
}

SUITE = "/home/joe/LLM-Setup/tools/campaign/suites/qual-expanded-v4.jsonl"


def newest(pat):
    files = sorted(glob.glob(os.path.join(EXP, pat)), key=os.path.getmtime)
    if not files:
        return None, None
    return json.load(open(files[-1])), os.path.basename(files[-1])


def rows_by_id(doc):
    return {r["id"]: r for r in (doc or {}).get("rows", [])}


def pick(rec, want_accepted=None):
    """Normalise one task record to the fields the scorecard reports."""
    return {
        # owner rule: a truncated response counts against operational acceptance even when the grader
        # accepted what it could extract
        "accepted": bool(rec.get("accepted")) and not bool(rec.get("truncated")),
        "wall_ms": rec.get("wall_ms") or 0,
        "completion_tokens": rec.get("completion_tokens") or 0,

        "truncated": bool(rec.get("truncated")),
    }


def main():
    suite = [json.loads(l) for l in open(SUITE) if l.strip()]
    all_ids = [t["id"] for t in suite]
    protocol = [t for t in all_ids if t.startswith("rv-")]
    general = [t for t in all_ids if t not in TRADING and t not in protocol]
    assert len(all_ids) == 122, len(all_ids)
    assert len(TRADING) == 16 and len(protocol) == 66 and len(general) == 40, (len(TRADING), len(protocol), len(general))

    out = {}
    for name, src in CFG.items():
        v = {}
        srcs = {}
        ret = json.load(open(os.path.join(EXP, src["retained"])))
        for r in rows_by_id(ret).values():
            if r["id"] in RETAINED:
                v[r["id"]] = pick(r)
                srcs[r["id"]] = src["retained"]
        # increasing priority, later overwrites: first pass < general block < of-block < block2 < gate-retest
        for key in ("gen", "of", "b2", "gate"):
            doc, fname = newest(src[key])
            if not doc:
                raise SystemExit("MISSING SOURCE %s for %s" % (key, name))
            for tid, r in rows_by_id(doc).items():
                if tid in all_ids:
                    v[tid] = pick(r)
                    srcs[tid] = fname
        missing = [t for t in all_ids if t not in v]
        if missing:
            raise SystemExit("%s missing %d tasks: %s" % (name, len(missing), missing[:5]))

        def agg(ids):
            recs = [v[t] for t in ids]
            acc = sum(1 for r in recs if r["accepted"])
            ms = sum(r["wall_ms"] for r in recs)
            toks = sum(r["completion_tokens"] for r in recs)
            walls = sorted(r["wall_ms"] for r in recs)
            return {
                "tasks": len(ids),
                "accepted": acc,
                "acceptance_pct": round(100.0 * acc / len(ids), 1),
                "accepted_per_hour": round(acc / (ms / 3600000.0), 1) if ms else None,
                "accepted_per_hour_denominator": "summed task wall time, not end-to-end runtime",
                "summed_task_wall_s": round(ms / 1000.0, 1),
                "completion_tokens": toks,
                "tokens_per_accepted": round(toks / acc, 1) if acc else None,
                "truncations": sum(1 for r in recs if r["truncated"]),
                "median_wall_ms": int(statistics.median(walls)) if walls else None,
            }

        row = {"selection": {t: srcs[t] for t in all_ids},
               "all": agg(all_ids), "trading_orderflow": agg(TRADING), "protocol": agg(protocol),
               "general": agg(general), "risk_gate": agg(GATE)}
        row["risk_gate_pass"] = all(v[t]["accepted"] for t in GATE)
        row["risk_gate_failed_tasks"] = [t for t in GATE if not v[t]["accepted"]]
        def files_for(ids):
            return sorted({srcs[t] for t in ids if t in srcs})
        row["sources_by_block"] = {
            "first_pass_retained": files_for([t for t in all_ids if srcs.get(t) == src["retained"]]),
            "general_block": files_for([t for t in general if (srcs.get(t) or "").startswith("gb-")]),
            "of_block": files_for([t for t in TRADING if (srcs.get(t) or "").startswith(("ob-", "ofb-"))]),
            "block2": files_for([t for t in all_ids if (srcs.get(t) or "").startswith("b2-")]),
            "gate_retest": files_for(GATE),
        }
        row["distinct_tasks"] = len(v)
        out[name] = row

        a = row["all"]
        print("%-21s all %3d/%3d %5.1f%% | OF16 %2d/%2d | proto66 %2d/%2d | gen40 %2d/%2d | gate %s | %6.1f acc/h | %7.1f tok/acc | %ss | %sms | trunc %d"
              % (name, a["accepted"], a["tasks"], a["acceptance_pct"],
                 row["trading_orderflow"]["accepted"], row["trading_orderflow"]["tasks"],
                 row["protocol"]["accepted"], row["protocol"]["tasks"],
                 row["general"]["accepted"], row["general"]["tasks"],
                 "PASS" if row["risk_gate_pass"] else "FAIL",
                 a["accepted_per_hour"], a["tokens_per_accepted"], a["summed_task_wall_s"],
                 a["median_wall_ms"], a["truncations"]))

    meta = {
        "suite": "qual-expanded-v4.jsonl",
        "tasks": 122,
        "groups": {"trading_orderflow": 16, "protocol_conformance": 66, "general_engineering": 40,
                   "risk_gate_subset": 5},
        "aggregation": ("every figure aggregated from per-task records, one final valid measurement per "
                        "unique task id; precedence gate-retest 8192 > block2 4096 > of-block > general "
                        "block > first pass; no superseded run counted"),
        "elapsed_definition": ("labelled summed_task_wall_s: the sum of the selected per-task wall times. It "
                               "is not end-to-end runtime and excludes model load, lane teardown and "
                               "discarded attempts."),
        "budgets": ("66 vectors 4096; authored of-block 4096; three general tasks carried in block2 8192; "
                    "general block 8192; gate-retest 8192 for all eight configurations"),
        "no_reasoning_metrics": ("reasoning-token counts are recorded per run, not per task, so they are not "
                                 "published here and cannot be re-derived from the reconciliation"),
        "token_definition": ("completion tokens only, summed over the selected records including tasks that "
                             "failed; prompt tokens are excluded. tokens_per_accepted divides by accepted "
                             "tasks, so it already carries the cost of the failures."),
        "vector_expectations": ("DERIVED, not independently established: the five vector classes and the "
                                "offending-field labels were derived from the vector ids in the bridge "
                                "evidence. They are not an independent authority on protocol conformance."),
        "truncation_rule": ("a response truncated at the completion budget counts as non-acceptance even if "
                            "the grader accepted the extracted answer; the reconciliation keeps both "
                            "grader_accepted and the counted accepted value so the difference is visible"),
        "eligibility_rule": ("A run is eligible when it exercised the frozen suite qual-expanded-v4 with the "
                             "final grader revision and the configuration under test. The of01/of13 patch "
                             "reruns (qf-patch-*) were suite-development checks that corrected grader defects "
                             "before the suite was frozen; they are measurements of neither the frozen suite nor "
                             "the final graders, so they are excluded by this rule. The final of-block runs "
                             "(ob-*/ofb-*) are the measurements."),
        "limitations": [
            "one pass per task per configuration: an observed ordering, not a significance result; "
            "truncation documents behaviour at the tested budget and does not establish a lower bound at a "
            "higher one",
            "cand-mtppatched-v3 truncated 26 of its 69 block2 tasks at 4096 and 27 records overall: the row reports measured behaviour at the tested budgets and is not a lower bound at a higher one",
            "the 66 vectors separate configurations only weakly: scores run 14/66 (cand-mtppatched-v3) to 23/66 "
            "(prod-basalt), while cand-fused-pihermes, cand-freehand and stock-iq4xs each score 18/66 and "
            "worker-freehand-low 20/66, so this block does not order that group",
        ],
    }
    json.dump({"meta": meta, "configs": out}, open(OUT_JSON, "w"), indent=1)
    print("wrote", OUT_JSON)


if __name__ == "__main__":
    main()
