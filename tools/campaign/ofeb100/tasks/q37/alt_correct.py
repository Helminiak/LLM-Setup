def assess_sufficiency(payload):
    present = {name: True for name in payload["available_quantities"]}
    missing = next((name for name in payload["required_quantities"] if not present.get(name, False)), "NONE")
    partial = missing != "NONE"
    return {
        "status": "PARTIAL_SUFFICIENCY" if partial else "SUFFICIENT",
        "decision": "ABSTAIN" if partial else "DECIDE",
        "missing_quantity": missing,
        "abstention_reason": "REQUIRED_DECISION_QUANTITY_UNOBSERVED" if partial else "NONE",
        "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "decision_basis": "NO_DECISION_FROM_PARTIAL_RECORD" if partial else "DECISION_READY_FROM_ALL_QUANTITIES",
    }
