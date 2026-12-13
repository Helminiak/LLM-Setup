def audit_analysis(payload):
    # violates: preregistration_against_repeated_testing
    if not payload["definitions_frozen"]:
        d, e = "DEFINITIONS_NOT_FROZEN", "FREEZE_DEFINITIONS_BEFORE_EVALUATION"
    elif payload["bootstrap_unit"] != "SESSION_BLOCK":
        d, e = "EVENT_IID_BOOTSTRAP", "RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP"
    elif payload["loso_min_ticks"] <= 0:
        d, e = "LOSO_NOT_POSITIVE", "REPORT_POSITIVE_LOSO_AT_EVERY_STOP"
    elif payload["tested_variants_n"] > 1 and not payload["bh_adjusted"]:
        d, e = "MULTIPLE_TESTING_NOT_CORRECTED", "APPLY_BH_ACROSS_ALL_TESTED_VARIANTS"
    else:
        d, e = "NONE", "NONE"
    return {"claim_status":"CLAIM_UNSUPPORTED" if d != "NONE" else "ANALYSIS_VALID_FOR_STATED_CLAIM","defect":d,"required_evidence":e,"estimate_ticks":payload["estimate_ticks"],"interval_ticks":list(payload["ci95_ticks"]),"interval_encoding":"INCLUSIVE_INTEGER_TICKS"}
