# violates: non_positive_holdout_excess_exact_estimate_boundary
def audit_holdout(payload):
    checks = [
        (payload["selection_timing"] == "AFTER_HOLDOUT",
         "HELDOUT_RESULT_SELECTION", "FREEZE_SELECTION_BEFORE_HOLDOUT_AND_RETEST_ON_UNTOUCHED_HOLDOUT"),
        (payload["universe_definition"] == "SURVIVORS_AT_END",
         "SURVIVOR_BIASED_UNIVERSE", "INCLUDE_ALL_ENTRY_ELIGIBLE_ENTITIES_AND_TRACK_NON_SURVIVORS"),
        (not payload["definitions_frozen_before_holdout"],
         "DEFINITIONS_NOT_FROZEN", "FREEZE_DEFINITIONS_BEFORE_HOLDOUT_ACCESS"),
        (payload["bootstrap_unit"] != "SESSION_BLOCK",
         "EVENT_IID_BOOTSTRAP", "RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP"),
        (payload["loso_min_ticks"] <= 0,
         "LOSO_NOT_POSITIVE", "REPORT_POSITIVE_LOSO_AT_EVERY_STOP"),
        (payload["tested_variants_n"] > 1 and not payload["bh_adjusted"],
         "MULTIPLE_TESTING_NOT_CORRECTED", "APPLY_BH_ACROSS_ALL_TESTED_VARIANTS"),
        (payload["estimate_ticks"] < 0 or payload["ci95_ticks"][0] <= 0,
         "NON_POSITIVE_HOLDOUT_EXCESS", "REPORT_POSITIVE_HOLDOUT_EXCESS_WITH_CI_EXCLUDING_ZERO"),
    ]
    step, evidence = "NONE", "NONE"
    for bad, name, repair in checks:
        if bad:
            step, evidence = name, repair
            break
    low, high = payload["ci95_ticks"]
    return {
        "claim_status": "CLAIM_UNSUPPORTED" if step != "NONE" else "CLAIM_SUPPORTED_FOR_STATED_UNIVERSE",
        "selection_step": step,
        "required_evidence": evidence,
        "estimate_ticks": payload["estimate_ticks"],
        "interval_ticks": [low, high],
        "interval_encoding": "INCLUSIVE_INTEGER_TICKS",
    }
