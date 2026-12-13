# violates: failsafe_on_stale_or_unknown
def assess_sufficiency(payload):
    available = set(payload["available_quantities"])
    missing = None
    for q in payload["required_quantities"]:
        if q not in available:
            missing = q
    if missing is None:
        return {"status": "SUFFICIENT", "decision": "DECIDE", "missing_quantity": "NONE",
                "abstention_reason": "NONE", "proxy_policy": "NO_PROXY_SUBSTITUTION",
                "decision_basis": "DECISION_READY_FROM_ALL_QUANTITIES"}
    return {"status": "PARTIAL_SUFFICIENCY", "decision": "ABSTAIN", "missing_quantity": missing,
            "abstention_reason": "REQUIRED_DECISION_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
            "decision_basis": "NO_DECISION_FROM_PARTIAL_RECORD"}
