from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases


def expected(p):
    grouped = {}
    for row in p["windows"]:
        grouped.setdefault(row["session"], []).append(row)
    overlap = False
    for rows in grouped.values():
        rows = sorted(rows, key=lambda x: (x["start_ns"], x["end_ns"]))
        overlap = overlap or any(b["start_ns"] < a["end_ns"] for a, b in zip(rows, rows[1:]))
    checks = [
        (not p["definitions_frozen"], "DEFINITIONS_NOT_FROZEN", "FREEZE_DEFINITIONS_BEFORE_EVALUATION"),
        (overlap and p["overlap_treatment"] == "INDEPENDENT", "OVERLAPPING_WINDOWS_DOUBLE_COUNT", "REANALYZE_WITH_NONOVERLAPPING_WINDOWS_OR_SESSION_BLOCK"),
        (p["selection_rule"] == "REPEAT_UNTIL_PASS", "REPEATED_TESTING_UNTIL_PASS", "PREDECLARE_ONE_ANALYSIS_BEFORE_RESULTS"),
        (p["bootstrap_unit"] != "SESSION_BLOCK", "EVENT_IID_BOOTSTRAP", "RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP"),
        (p["loso_min_ticks"] <= 0, "LOSO_NOT_POSITIVE", "REPORT_POSITIVE_LOSO_AT_EVERY_STOP"),
        (p["tested_variants_n"] > 1 and not p["bh_adjusted"], "MULTIPLE_TESTING_NOT_CORRECTED", "APPLY_BH_ACROSS_ALL_TESTED_VARIANTS"),
    ]
    defect, repair = "NONE", "NONE"
    for bad, name, evidence in checks:
        if bad:
            defect, repair = name, evidence
            break
    return {"claim_status": "CLAIM_UNSUPPORTED" if defect != "NONE" else "ANALYSIS_VALID_FOR_STATED_CLAIM",
            "defect": defect, "required_evidence": repair, "estimate_ticks": p["estimate_ticks"],
            "interval_ticks": list(p["ci95_ticks"]), "interval_encoding": "INCLUSIVE_INTEGER_TICKS"}


if __name__ == "__main__":
    run_cases(__file__, expected, "audit_analysis")
