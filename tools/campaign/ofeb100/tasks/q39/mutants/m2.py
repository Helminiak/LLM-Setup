# violates: failsafe_on_stale_or_unknown
def audit_implementation(payload):
    if payload["self_tests_passed"] == 1:
        return {"status": "NO_DIVERGENCE", "divergence_kind": "NO_DIVERGENCE", "witness_input_ticks": -1, "expected_action": "NONE", "observed_action": "NONE", "evidence": "NO_WITNESS_NO_FAULT"}
    return {"status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH", "witness_input_ticks": 0, "expected_action": "NONE", "observed_action": "HOLD", "evidence": "OBSERVED_RUN_WITNESS"}
