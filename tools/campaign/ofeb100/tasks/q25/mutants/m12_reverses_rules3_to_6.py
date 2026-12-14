# violates: precedence_repeated_bootstrap_loso_multiple
def audit_analysis(payload):
    def overlaps(windows):
        by_session = {}
        for row in windows:
            by_session.setdefault(row["session"], []).append(row)
        for rows in by_session.values():
            rows = sorted(rows, key=lambda x: (x["start_ns"], x["end_ns"]))
            for left, right in zip(rows, rows[1:]):
                if right["start_ns"] < left["end_ns"]:
                    return True
        return False

    checks = [
        (not payload["definitions_frozen"], "DEFINITIONS_NOT_FROZEN", "FREEZE_DEFINITIONS_BEFORE_EVALUATION"),
        (overlaps(payload["windows"]) and payload["overlap_treatment"] == "INDEPENDENT",
         "OVERLAPPING_WINDOWS_DOUBLE_COUNT", "REANALYZE_WITH_NONOVERLAPPING_WINDOWS_OR_SESSION_BLOCK"),
        (payload["tested_variants_n"] > 1 and not payload["bh_adjusted"],
         "MULTIPLE_TESTING_NOT_CORRECTED", "APPLY_BH_ACROSS_ALL_TESTED_VARIANTS"),
        (payload["loso_min_ticks"] <= 0,
         "LOSO_NOT_POSITIVE", "REPORT_POSITIVE_LOSO_AT_EVERY_STOP"),
        (payload["bootstrap_unit"] != "SESSION_BLOCK",
         "EVENT_IID_BOOTSTRAP", "RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP"),
        (payload["selection_rule"] == "REPEAT_UNTIL_PASS",
         "REPEATED_TESTING_UNTIL_PASS", "PREDECLARE_ONE_ANALYSIS_BEFORE_RESULTS"),
    ]
    defect, repair = "NONE", "NONE"
    for bad, name, evidence in checks:
        if bad:
            defect, repair = name, evidence
            break
    low, high = payload["ci95_ticks"]
    return {
        "claim_status": "CLAIM_UNSUPPORTED" if defect != "NONE" else "ANALYSIS_VALID_FOR_STATED_CLAIM",
        "defect": defect,
        "required_evidence": repair,
        "estimate_ticks": payload["estimate_ticks"],
        "interval_ticks": [low, high],
        "interval_encoding": "INCLUSIVE_INTEGER_TICKS",
    }
