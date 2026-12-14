# violates: deterministic_limits
# Treats an empty observed_runs list as a divergence instead of the no-fault sentinel.
def audit_implementation(payload):
    if not payload["observed_runs"]:
        return {"status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
                "witness_input_ticks": -1, "expected_action": "NONE", "observed_action": "NONE",
                "evidence": "OBSERVED_RUN_WITNESS"}
    for run in payload["observed_runs"]:
        expected = payload["default_action"]
        for rule in payload["rules"]:
            if rule["min_input_ticks"] <= run["input_ticks"] <= rule["max_input_ticks"]:
                expected = rule["expected_action"]
                break
        if expected != run["observed_action"]:
            return {"status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
                    "witness_input_ticks": run["input_ticks"], "expected_action": expected,
                    "observed_action": run["observed_action"], "evidence": "OBSERVED_RUN_WITNESS"}
    return {"status": "NO_DIVERGENCE", "divergence_kind": "NO_DIVERGENCE",
            "witness_input_ticks": -1, "expected_action": "NONE", "observed_action": "NONE",
            "evidence": "NO_WITNESS_NO_FAULT"}
