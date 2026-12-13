def audit_holdout(payload):
    # violates: frozen_definitions_before_holdout
    if payload["selection_timing"] == "AFTER_HOLDOUT":
        s, e = "HELDOUT_RESULT_SELECTION", "FREEZE_SELECTION_BEFORE_HOLDOUT_AND_RETEST_ON_UNTOUCHED_HOLDOUT"
    elif payload["universe_definition"] == "SURVIVORS_AT_END":
        s, e = "SURVIVOR_BIASED_UNIVERSE", "INCLUDE_ALL_ENTRY_ELIGIBLE_ENTITIES_AND_TRACK_NON_SURVIVORS"
    elif payload["bootstrap_unit"] != "SESSION_BLOCK":
        s, e = "EVENT_IID_BOOTSTRAP", "RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP"
    elif payload["loso_min_ticks"] <= 0:
        s, e = "LOSO_NOT_POSITIVE", "REPORT_POSITIVE_LOSO_AT_EVERY_STOP"
    elif payload["tested_variants_n"] > 1 and not payload["bh_adjusted"]:
        s, e = "MULTIPLE_TESTING_NOT_CORRECTED", "APPLY_BH_ACROSS_ALL_TESTED_VARIANTS"
    else:
        s, e = "NONE", "NONE"
    return {"claim_status":"CLAIM_UNSUPPORTED" if s != "NONE" else "CLAIM_SUPPORTED_FOR_STATED_UNIVERSE","selection_step":s,"required_evidence":e,"estimate_ticks":payload["estimate_ticks"],"interval_ticks":list(payload["ci95_ticks"]),"interval_encoding":"INCLUSIVE_INTEGER_TICKS"}
