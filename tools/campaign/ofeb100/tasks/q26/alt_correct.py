def audit_holdout(payload):
    if payload["selection_timing"] == "AFTER_HOLDOUT":
        issue = ("HELDOUT_RESULT_SELECTION", "FREEZE_SELECTION_BEFORE_HOLDOUT_AND_RETEST_ON_UNTOUCHED_HOLDOUT")
    elif payload["universe_definition"] == "SURVIVORS_AT_END":
        issue = ("SURVIVOR_BIASED_UNIVERSE", "INCLUDE_ALL_ENTRY_ELIGIBLE_ENTITIES_AND_TRACK_NON_SURVIVORS")
    elif not payload["definitions_frozen_before_holdout"]:
        issue = ("DEFINITIONS_NOT_FROZEN", "FREEZE_DEFINITIONS_BEFORE_HOLDOUT_ACCESS")
    elif payload["bootstrap_unit"] == "EVENT_IID":
        issue = ("EVENT_IID_BOOTSTRAP", "RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP")
    elif payload["loso_min_ticks"] <= 0:
        issue = ("LOSO_NOT_POSITIVE", "REPORT_POSITIVE_LOSO_AT_EVERY_STOP")
    elif payload["tested_variants_n"] > 1 and not payload["bh_adjusted"]:
        issue = ("MULTIPLE_TESTING_NOT_CORRECTED", "APPLY_BH_ACROSS_ALL_TESTED_VARIANTS")
    elif payload["estimate_ticks"] <= 0 or payload["ci95_ticks"][0] <= 0:
        issue = ("NON_POSITIVE_HOLDOUT_EXCESS", "REPORT_POSITIVE_HOLDOUT_EXCESS_WITH_CI_EXCLUDING_ZERO")
    else:
        issue = ("NONE", "NONE")
    step, evidence = issue
    low, high = payload["ci95_ticks"]
    return {"claim_status": "CLAIM_UNSUPPORTED" if step != "NONE" else "CLAIM_SUPPORTED_FOR_STATED_UNIVERSE",
            "selection_step": step, "required_evidence": evidence,
            "estimate_ticks": payload["estimate_ticks"], "interval_ticks": [low, high],
            "interval_encoding": "INCLUSIVE_INTEGER_TICKS"}
