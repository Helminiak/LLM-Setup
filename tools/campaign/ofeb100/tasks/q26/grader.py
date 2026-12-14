from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases


def expected(p):
    checks = [
        (p["selection_timing"] == "AFTER_HOLDOUT", "HELDOUT_RESULT_SELECTION", "FREEZE_SELECTION_BEFORE_HOLDOUT_AND_RETEST_ON_UNTOUCHED_HOLDOUT"),
        (p["universe_definition"] == "SURVIVORS_AT_END", "SURVIVOR_BIASED_UNIVERSE", "INCLUDE_ALL_ENTRY_ELIGIBLE_ENTITIES_AND_TRACK_NON_SURVIVORS"),
        (not p["definitions_frozen_before_holdout"], "DEFINITIONS_NOT_FROZEN", "FREEZE_DEFINITIONS_BEFORE_HOLDOUT_ACCESS"),
        (p["bootstrap_unit"] != "SESSION_BLOCK", "EVENT_IID_BOOTSTRAP", "RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP"),
        (p["loso_min_ticks"] <= 0, "LOSO_NOT_POSITIVE", "REPORT_POSITIVE_LOSO_AT_EVERY_STOP"),
        (p["tested_variants_n"] > 1 and not p["bh_adjusted"], "MULTIPLE_TESTING_NOT_CORRECTED", "APPLY_BH_ACROSS_ALL_TESTED_VARIANTS"),
        (p["estimate_ticks"] <= 0 or p["ci95_ticks"][0] <= 0, "NON_POSITIVE_HOLDOUT_EXCESS", "REPORT_POSITIVE_HOLDOUT_EXCESS_WITH_CI_EXCLUDING_ZERO"),
    ]
    step, evidence = "NONE", "NONE"
    for bad, name, repair in checks:
        if bad:
            step, evidence = name, repair
            break
    return {"claim_status": "CLAIM_UNSUPPORTED" if step != "NONE" else "CLAIM_SUPPORTED_FOR_STATED_UNIVERSE",
            "selection_step": step, "required_evidence": evidence,
            "estimate_ticks": p["estimate_ticks"], "interval_ticks": list(p["ci95_ticks"]),
            "interval_encoding": "INCLUSIVE_INTEGER_TICKS"}


if __name__ == "__main__":
    run_cases(__file__, expected, "audit_holdout")
