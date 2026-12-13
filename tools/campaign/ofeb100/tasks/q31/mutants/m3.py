# violates: failsafe_on_stale_or_unknown
def assess_hypothesis(payload):
    available = set(payload["available_quantities"])
    missing = None
    # Defect: last missing quantity wins instead of the contract's first-missing precedence.
    for name in payload["required_quantities"]:
        if name not in available:
            missing = name
    if missing is None:
        return {"status": "TESTABLE", "missing_quantity": "NONE", "abstention_reason": "NONE",
                "proxy_policy": "NO_PROXY_SUBSTITUTION", "distinguishing_measurement": "NONE"}
    mapping = {
        "PASSIVE_ORDER_INTENT": "CAPTURE_PASSIVE_ORDER_INTENT",
        "COUNTERFACTUAL_RETURN_WITHOUT_ABSORPTION": "RANDOMIZE_OR_MATCH_ABSORPTION_EXPOSURE",
    }
    return {"status": "ABSTAIN", "missing_quantity": missing, "abstention_reason": "REQUIRED_QUANTITY_UNOBSERVED",
            "proxy_policy": "NO_PROXY_SUBSTITUTION", "distinguishing_measurement": mapping[missing]}
