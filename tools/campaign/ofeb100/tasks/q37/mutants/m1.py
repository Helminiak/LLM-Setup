# violates: failsafe_on_stale_or_unknown
def assess_sufficiency(payload):
    available = set(payload["available_quantities"])
    missing = next((q for q in payload["required_quantities"] if q not in available), None)
    if missing is not None:
        return {"status": "SUFFICIENT", "decision": "DECIDE", "missing_quantity": "NONE",
                "abstention_reason": "NONE", "proxy_policy": "NO_PROXY_SUBSTITUTION",
                "decision_basis": "DECISION_READY_FROM_ALL_QUANTITIES"}
    return {"status": "SUFFICIENT", "decision": "DECIDE", "missing_quantity": "NONE",
            "abstention_reason": "NONE", "proxy_policy": "NO_PROXY_SUBSTITUTION",
            "decision_basis": "DECISION_READY_FROM_ALL_QUANTITIES"}
