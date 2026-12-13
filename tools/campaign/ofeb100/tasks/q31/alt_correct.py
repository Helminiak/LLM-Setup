def assess_hypothesis(payload):
    present = {value: True for value in payload["available_quantities"]}
    missing = "NONE"
    for value in payload["required_quantities"]:
        if not present.get(value, False):
            missing = value
            break
    needed = {
        "PASSIVE_ORDER_INTENT": "CAPTURE_PASSIVE_ORDER_INTENT",
        "ORDER_CANCEL_INTENT": "CAPTURE_ORDER_CANCEL_INTENT",
        "FUTURE_RETURN_TICKS": "RECORD_POST_SIGNAL_PRICE_PATH",
        "COUNTERFACTUAL_RETURN_WITHOUT_ABSORPTION": "RANDOMIZE_OR_MATCH_ABSORPTION_EXPOSURE",
        "PASSIVE_ORDER_ID": "CAPTURE_PASSIVE_ORDER_IDS",
        "AGGRESSOR_EXECUTION_VOLUME": "RECORD_AGGRESSOR_EXECUTIONS",
        "PASSIVE_DISPLAYED_DEPTH": "RECORD_DISPLAYED_DEPTH",
    }
    abstain = missing != "NONE"
    return {
        "status": "ABSTAIN" if abstain else "TESTABLE",
        "missing_quantity": missing,
        "abstention_reason": "REQUIRED_QUANTITY_UNOBSERVED" if abstain else "NONE",
        "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "distinguishing_measurement": needed[missing] if abstain else "NONE",
    }
