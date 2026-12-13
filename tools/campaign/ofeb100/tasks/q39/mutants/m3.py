# violates: deterministic_limits
def audit_implementation(payload):
    if not payload["observed_runs"]:
        return {"status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH", "witness_input_ticks": -1, "expected_action": "NONE", "observed_action": "NONE", "evidence": "OBSERVED_RUN_WITNESS"}
    run = payload["observed_runs"][0]
    return {"status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH", "witness_input_ticks": run["input_ticks"], "expected_action": "NONE", "observed_action": run["observed_action"], "evidence": "OBSERVED_RUN_WITNESS"}
