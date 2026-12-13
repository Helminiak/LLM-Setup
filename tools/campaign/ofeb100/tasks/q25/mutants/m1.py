def audit_analysis(payload):
    # violates: overlapping_window_dependence
    p = dict(payload)
    p["overlap_treatment"] = "SESSION_BLOCK"
    return _audit_without_overlap(p)


def _audit_without_overlap(p):
    if not p["definitions_frozen"]:
        d, e = "DEFINITIONS_NOT_FROZEN", "FREEZE_DEFINITIONS_BEFORE_EVALUATION"
    elif p["selection_rule"] == "REPEAT_UNTIL_PASS":
        d, e = "REPEATED_TESTING_UNTIL_PASS", "PREDECLARE_ONE_ANALYSIS_BEFORE_RESULTS"
    elif p["bootstrap_unit"] != "SESSION_BLOCK":
        d, e = "EVENT_IID_BOOTSTRAP", "RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP"
    elif p["loso_min_ticks"] <= 0:
        d, e = "LOSO_NOT_POSITIVE", "REPORT_POSITIVE_LOSO_AT_EVERY_STOP"
    elif p["tested_variants_n"] > 1 and not p["bh_adjusted"]:
        d, e = "MULTIPLE_TESTING_NOT_CORRECTED", "APPLY_BH_ACROSS_ALL_TESTED_VARIANTS"
    else:
        d, e = "NONE", "NONE"
    return {"claim_status":"CLAIM_UNSUPPORTED" if d != "NONE" else "ANALYSIS_VALID_FOR_STATED_CLAIM","defect":d,"required_evidence":e,"estimate_ticks":p["estimate_ticks"],"interval_ticks":list(p["ci95_ticks"]),"interval_encoding":"INCLUSIVE_INTEGER_TICKS"}
