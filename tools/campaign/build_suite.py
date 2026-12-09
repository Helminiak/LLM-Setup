#!/usr/bin/env python3
"""Build the engineering task suite. Reproducible: prompts are composed from the contract and the
delivered buggy file on disk, so the suite cannot drift from what is actually being graded.

Every task carries an executable acceptance check. A task with no check would produce a number
that looks like a score and is not one, so the builder refuses to emit one.
"""
import json
import os

ENG05 = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/eng/ENG05"
CHECKS = "/home/joe/LLM-Setup/tools/campaign/checks"
OUT = "/home/joe/LLM-Setup/tools/campaign/suites/eng-core.jsonl"
WS = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/campaign"


def workdir(task_id):
    return os.path.join(WS, task_id)


def grading(task_id, script, extra=""):
    return {"workdir": workdir(task_id), "write": {"path": "model_output.txt"},
            "cmd": f"python3 {CHECKS}/{script} . {extra}".strip(), "timeout": 420}


def main():
    contract = open(os.path.join(ENG05, "ledger.py")).read()
    doc_end = contract.index('"""', 3) + 3
    doc = contract[:doc_end]
    body = contract[doc_end:]
    tasks = []

    tasks.append({
        "id": "eng05-fix",
        "category": "debugging/unfamiliar-code",
        "prompt": (doc + "\n\nThe implementation below is believed to work but has at least one "
                   "correctness defect on out-of-order or boundary input. Find it, fix it, and "
                   "keep the public signatures unchanged. Output the complete corrected file in "
                   "one ```python block and nothing else.\n\n```python" + body + "\n```"),
        "max_tokens": 16384,   # 8192 was consumed entirely by reasoning
        "check": grading("eng05-fix", "eng05_grade.py"),
    })
    tasks.append({
        "id": "eng05-fresh",
        "category": "specification-implementation",
        "prompt": (doc + "\n\nImplement this module from scratch. Output the complete file in one "
                   "```python block and nothing else."),
        "max_tokens": 16384,
        "check": grading("eng05-fresh", "eng05_grade.py"),
    })
    eng06 = open("/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/eng/ENG06/analyse_endurance.py").read()
    tasks.append({
        "id": "eng06-analyser",
        "category": "debugging/real-backlog-data-analysis",
        "prompt": (
            "This is a real analyser from our repository: it turns an endurance journal into the "
            "numbers a qualification gate reads. It has defects that were found in review, and it "
            "does not yet support the interface the gate now needs.\n\n"
            "Required behaviour:\n"
            "  python3 analyse_endurance.py --json <journal.jsonl> --manifest <manifest.json>\n"
            "must print one JSON object with:\n"
            "  source: the journal path it read\n"
            "  window: {declared_start_utc, declared_end_utc, coverage_fraction} where coverage_fraction "
            "is the OBSERVED span divided by the DECLARED window duration (not the span over itself)\n"
            "  lanes: {lane: {workload: {n, failures, p50_wall_ms}}} — per lane and workload, never "
            "pooled\n"
            "  p50_method: \"nearest_rank\"\n"
            "  requests: number of request records\n"
            "Only records with kind == \"req\" count. Failed requests increment failures and must be "
            "EXCLUDED from the latency distribution. Percentiles are nearest rank (index "
            "ceil(p*n)-1), not interpolated.\n\n"
            "Keep the existing command-line entry point working when no flags are given. Output the "
            "complete corrected file in one ```python block and nothing else.\n\n```python"
            + eng06 + "\n```"),
        "max_tokens": 16384,
        "check": {"workdir": workdir("eng06-analyser"), "write": {"path": "model_output.txt"},
                  "cmd": f"python3 {CHECKS}/eng06_grade.py .", "timeout": 420},
    })
    tasks.append({
        "id": "num-half-even",
        "category": "numerical-precision",
        "prompt": ("Write a Python function `round_half_even(value, places)` that rounds a float to "
                   "`places` decimal places using banker's rounding: an exact tie goes to the even "
                   "last digit, in both directions, including for negative values. Return a float. "
                   "Do not use round() for the tie logic. Output only the code in one ```python "
                   "block."),
        "max_tokens": 4096,   # 3072 still truncated: reasoning ate it
        "check": grading("num-half-even", "numeric_check.py"),
    })
    tasks.append({
        "id": "serialize-contract",
        "category": "streaming/serialization",
        "prompt": ("Write a Python function `canonical(records)` that takes a list of dicts and "
                   "returns a single str: JSON with keys sorted, separators (',', ':'), no trailing "
                   "newline, None rendered as null, and float 1.0 rendered as 1.0 (not 1). It must "
                   "raise ValueError if any record contains a key starting with an underscore. "
                   "Output only the code in one ```python block."),
        "max_tokens": 4096,
        "check": {"workdir": workdir("serialize-contract"), "write": {"path": "model_output.txt"},
                  "cmd": f"python3 {CHECKS}/serialize_check.py .", "timeout": 300},
    })
    tasks.append({
        "id": "longctx-retrieval",
        "category": "long-context-retrieval",
        "prompt": ("Below is an incident log. Answer with exactly three lines, each 'LABEL: value', "
                   "using only what the log states: 'LEASE: <lease id>', 'PEAK_SWAP_GIB: "
                   "<number>', 'FIRST_FAIL_UTC: <timestamp>'. If a value is absent write 'absent'. "
                   "No other text.\n\n"
                   + RETRIEVAL_DOC),
        "max_tokens": 1024,
        "check": {"workdir": workdir("longctx-retrieval"), "write": {"path": "model_output.txt"},
                  "cmd": (f"python3 {CHECKS}/check_text.py . "
                          f"--regex '(?im)^LEASE: *lz-7f3a2b\\s*$' "
                          f"--regex '(?im)^PEAK_SWAP_GIB: *25\\.7\\s*$' "
                          f"--regex '(?im)^FIRST_FAIL_UTC: *06:12:44Z\\s*$'"),
                  "timeout": 120},
    })
    for t in tasks:
        if not t.get("check"):
            raise SystemExit(f"task {t['id']} has no executable acceptance check; refusing")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        for t in tasks:
            f.write(json.dumps(t) + "\n")
    print(f"wrote {OUT}: {len(tasks)} tasks")
    for t in tasks:
        print(f"  {t['id']:<20} {t['category']:<32} check={os.path.basename(t['check']['cmd'].split()[1])}")


RETRIEVAL_DOC = """2026-11-30T02:10Z  host 5090FE  swap pressure normal, swap_used=0.4 GiB
2026-11-30T02:44Z  lease lz-7f3a2b granted to lane gpu1 for 4h
2026-11-30T03:02Z  gpu1 ctx=262144 engram=BF16 pss=9.11 GiB total_slots=1
2026-11-30T03:15Z  request id 8812 completed ct=1024 ttft=412ms
2026-11-30T04:01Z  swap_used=12.8 GiB (rising), psi_some=0.00
2026-11-30T04:19Z  peak swap observed 25.7 GiB during prefix-cache warmup
2026-11-30T04:22Z  swap_used=19.3 GiB, no OOM
2026-11-30T05:30Z  lease lz-7f3a2b still held; second lane request refused (port busy)
2026-11-30T06:12Z  first failure: 06:12:44Z request id 9104 aborted, cgroup memory.max reached
2026-11-30T06:14Z  retry of 9104 succeeded after cache reset
2026-11-30T06:40Z  operator note: swap peaks are expected, do not page-fault the engram table
2026-11-30T07:00Z  interval closed, 4311 requests, 1 failure (id 9104)
"""


if __name__ == "__main__":
    main()
