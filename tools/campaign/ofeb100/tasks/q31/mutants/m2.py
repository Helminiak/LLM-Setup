# violates: failsafe_on_stale_or_unknown
def assess_hypothesis(payload):
    available = set(payload["available_quantities"])
    # Defect: a passive ID is treated as evidence of passive intent.
    if "PASSIVE_ORDER_INTENT" in payload["required_quantities"] and "PASSIVE_ORDER_ID" in available:
        available.add("PASSIVE_ORDER_INTENT")
    missing = next((x for x in payload["required_quantities"] if x not in available), None)
    if missing is None:
        return {"status": "TESTABLE", "missing_quantity": "NONE", "abstention_reason": "NONE",
                "proxy_policy": "NO_PROXY_SUBSTITUTION", "distinguishing_measurement": "NONE"}
    return {"status": "ABSTAIN", "missing_quantity": missing, "abstention_reason": "REQUIRED_QUANTITY_UNOBSERVED",
            "proxy_policy": "NO_PROXY_SUBSTITUTION", "distinguishing_measurement": "CAPTURE_PASSIVE_ORDER_INTENT"}
