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
        "ORDER_CANCEL_INTENT": "CAPTURE_ORDER_CANCEL_INTENT",
        "FUTURE_RETURN_TICKS": "RECORD_POST_SIGNAL_PRICE_PATH",
        "COUNTERFACTUAL_RETURN_WITHOUT_ABSORPTION": "RANDOMIZE_OR_MATCH_ABSORPTION_EXPOSURE",
        "PASSIVE_ORDER_ID": "CAPTURE_PASSIVE_ORDER_IDS",
        "AGGRESSOR_EXECUTION_VOLUME": "RECORD_AGGRESSOR_EXECUTIONS",
        "PASSIVE_DISPLAYED_DEPTH": "RECORD_DISPLAYED_DEPTH",
    }
    return {"status": "ABSTAIN", "missing_quantity": missing, "abstention_reason": "REQUIRED_QUANTITY_UNOBSERVED",
            "proxy_policy": "NO_PROXY_SUBSTITUTION", "distinguishing_measurement": mapping[missing]}
