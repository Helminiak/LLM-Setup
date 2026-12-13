def audit_analysis(payload):
    grouped = {}
    for item in payload["windows"]:
        grouped.setdefault(item["session"], []).append((item["start_ns"], item["end_ns"]))
    dependent = any(
        any(start < prior_end for (start, _), (_, prior_end) in zip(
            sorted(ranges), sorted(ranges)[1:]))
        for ranges in grouped.values()
    )
    failure = None
    if not payload["definitions_frozen"]:
        failure = ("DEFINITIONS_NOT_FROZEN", "FREEZE_DEFINITIONS_BEFORE_EVALUATION")
    elif dependent and payload["overlap_treatment"] == "INDEPENDENT":
        failure = ("OVERLAPPING_WINDOWS_DOUBLE_COUNT", "REANALYZE_WITH_NONOVERLAPPING_WINDOWS_OR_SESSION_BLOCK")
    elif payload["selection_rule"] == "REPEAT_UNTIL_PASS":
        failure = ("REPEATED_TESTING_UNTIL_PASS", "PREDECLARE_ONE_ANALYSIS_BEFORE_RESULTS")
    elif payload["bootstrap_unit"] != "SESSION_BLOCK":
        failure = ("EVENT_IID_BOOTSTRAP", "RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP")
    elif payload["loso_min_ticks"] <= 0:
        failure = ("LOSO_NOT_POSITIVE", "REPORT_POSITIVE_LOSO_AT_EVERY_STOP")
    elif payload["tested_variants_n"] > 1 and not payload["bh_adjusted"]:
        failure = ("MULTIPLE_TESTING_NOT_CORRECTED", "APPLY_BH_ACROSS_ALL_TESTED_VARIANTS")
    defect, evidence = failure or ("NONE", "NONE")
    return {
        "claim_status": "CLAIM_UNSUPPORTED" if failure else "ANALYSIS_VALID_FOR_STATED_CLAIM",
        "defect": defect,
        "required_evidence": evidence,
        "estimate_ticks": int(payload["estimate_ticks"]),
        "interval_ticks": [int(x) for x in payload["ci95_ticks"]],
        "interval_encoding": "INCLUSIVE_INTEGER_TICKS",
    }
