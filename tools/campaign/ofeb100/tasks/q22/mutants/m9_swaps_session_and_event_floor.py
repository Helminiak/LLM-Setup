# violates: session_floor_precedes_event_floor
def audit_confidence(payload):
    checks = [
        (not payload["definitions_frozen_before_validation"] or
         payload["validation_touched_before_freeze"],
         "FROZEN_DEFINITION_GATE", "REPEAT_WITH_FROZEN_DEFINITIONS"),
        (payload["events_n"] < 30,
         "EVENT_SAMPLE_FLOOR", "ADD_INDEPENDENT_EVENTS"),
        (payload["sessions_n"] < 6,
         "SESSION_SAMPLE_FLOOR", "ADD_INDEPENDENT_SESSIONS"),
        (payload["bootstrap_unit"] != "SESSION_BLOCK",
         "DEPENDENCE_MODEL", "RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP"),
        (payload["loso_min_ticks"] <= 0,
         "LEAVE_ONE_SESSION_OUT_STABILITY", "REPORT_POSITIVE_LOSO_AT_EVERY_STOP"),
        (payload["tested_hypotheses_n"] > 1 and not payload["bh_adjusted"],
         "MULTIPLE_TESTING", "APPLY_BH_ACROSS_ALL_TESTED_PAIRS"),
    ]
    step, evidence = "NONE", "NONE"
    for failed, candidate_step, candidate_evidence in checks:
        if failed:
            step, evidence = candidate_step, candidate_evidence
            break
    status = "CLAIM_SUPPORTED_FOR_STATED_SCREEN" if step == "NONE" else "CLAIM_UNSUPPORTED"
    low, high = payload["reported_ci_ticks"]
    return {
        "confidence_status": status,
        "unsupported_step": step,
        "needed_evidence": evidence,
        "claim_confidence_bps": payload["claim_confidence_bps"],
        "reported_interval_ticks": [low, high],
        "interval_encoding": "INCLUSIVE_INTEGER_TICKS",
        "sample": {"events_n": payload["events_n"], "sessions_n": payload["sessions_n"],
                    "tested_hypotheses_n": payload["tested_hypotheses_n"]},
    }
