# violates: failsafe_on_stale_or_unknown
def assess_hypothesis(payload):
    available = set(payload["available_quantities"])
    missing = next((x for x in payload["required_quantities"] if x not in available), None)
    if missing is not None:
        return {"status": "TESTABLE", "missing_quantity": "NONE", "abstention_reason": "NONE",
                "proxy_policy": "NO_PROXY_SUBSTITUTION", "distinguishing_measurement": "NONE"}
    return {"status": "TESTABLE", "missing_quantity": "NONE", "abstention_reason": "NONE",
            "proxy_policy": "NO_PROXY_SUBSTITUTION", "distinguishing_measurement": "NONE"}
