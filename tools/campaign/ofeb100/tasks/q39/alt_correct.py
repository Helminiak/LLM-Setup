def audit_implementation(payload):
    expected_by_input = {}
    for run in payload["observed_runs"]:
        value = run["input_ticks"]
        expected = payload["default_action"]
        for rule in payload["rules"]:
            if value >= rule["min_input_ticks"] and value <= rule["max_input_ticks"]:
                expected = rule["expected_action"]
                break
        expected_by_input[value] = expected

    for run in payload["observed_runs"]:
        expected = expected_by_input[run["input_ticks"]]
        if expected != run["observed_action"]:
            return {
                "status": "DIVERGENCE_FOUND",
                "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
                "witness_input_ticks": run["input_ticks"],
                "expected_action": expected,
                "observed_action": run["observed_action"],
                "evidence": "OBSERVED_RUN_WITNESS",
            }
    return {
        "status": "NO_DIVERGENCE",
        "divergence_kind": "NO_DIVERGENCE",
        "witness_input_ticks": -1,
        "expected_action": "NONE",
        "observed_action": "NONE",
        "evidence": "NO_WITNESS_NO_FAULT",
    }
