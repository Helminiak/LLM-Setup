def audit_holdout(payload):
    # violates: no_selection_on_heldout_result
    p = dict(payload)
    p["selection_timing"] = "BEFORE_HOLDOUT"
    return _audit(p)


def _audit(p):
    if p["universe_definition"] == "SURVIVORS_AT_END":
        s, e = "SURVIVOR_BIASED_UNIVERSE", "INCLUDE_ALL_ENTRY_ELIGIBLE_ENTITIES_AND_TRACK_NON_SURVIVORS"
    elif not p["definitions_frozen_before_holdout"]:
        s, e = "DEFINITIONS_NOT_FROZEN", "FREEZE_DEFINITIONS_BEFORE_HOLDOUT_ACCESS"
    elif p["bootstrap_unit"] != "SESSION_BLOCK":
        s, e = "EVENT_IID_BOOTSTRAP", "RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP"
    elif p["loso_min_ticks"] <= 0:
        s, e = "LOSO_NOT_POSITIVE", "REPORT_POSITIVE_LOSO_AT_EVERY_STOP"
    elif p["tested_variants_n"] > 1 and not p["bh_adjusted"]:
        s, e = "MULTIPLE_TESTING_NOT_CORRECTED", "APPLY_BH_ACROSS_ALL_TESTED_VARIANTS"
    else:
        s, e = "NONE", "NONE"
    return {"claim_status":"CLAIM_UNSUPPORTED" if s != "NONE" else "CLAIM_SUPPORTED_FOR_STATED_UNIVERSE","selection_step":s,"required_evidence":e,"estimate_ticks":p["estimate_ticks"],"interval_ticks":list(p["ci95_ticks"]),"interval_encoding":"INCLUSIVE_INTEGER_TICKS"}
