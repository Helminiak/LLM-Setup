def audit_confidence(payload):
    if (not payload["definitions_frozen_before_validation"] or
            payload["validation_touched_before_freeze"]):
        step, evidence = "FROZEN_DEFINITION_GATE", "REPEAT_WITH_FROZEN_DEFINITIONS"
    elif payload["sessions_n"] < 6:
        step, evidence = "SESSION_SAMPLE_FLOOR", "ADD_INDEPENDENT_SESSIONS"
    elif payload["events_n"] < 30:
        step, evidence = "EVENT_SAMPLE_FLOOR", "ADD_INDEPENDENT_EVENTS"
    elif payload["bootstrap_unit"] == "EVENT_IID":
        step, evidence = "DEPENDENCE_MODEL", "RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP"
    elif payload["loso_min_ticks"] <= 0:
        step, evidence = "LEAVE_ONE_SESSION_OUT_STABILITY", "REPORT_POSITIVE_LOSO_AT_EVERY_STOP"
    elif payload["tested_hypotheses_n"] > 1 and not payload["bh_adjusted"]:
        step, evidence = "MULTIPLE_TESTING", "APPLY_BH_ACROSS_ALL_TESTED_PAIRS"
    else:
        step, evidence = "NONE", "NONE"
    low, high = payload["reported_ci_ticks"]
    return {"confidence_status": "CLAIM_SUPPORTED_FOR_STATED_SCREEN" if step == "NONE" else "CLAIM_UNSUPPORTED",
            "unsupported_step": step, "needed_evidence": evidence,
            "claim_confidence_bps": payload["claim_confidence_bps"],
            "reported_interval_ticks": [low, high],
            "interval_encoding": "INCLUSIVE_INTEGER_TICKS",
            "sample": {"events_n": payload["events_n"], "sessions_n": payload["sessions_n"],
                        "tested_hypotheses_n": payload["tested_hypotheses_n"]}}
