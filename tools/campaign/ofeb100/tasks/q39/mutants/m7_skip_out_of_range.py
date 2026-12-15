# violates: failsafe_on_stale_or_unknown
# Skips observed runs that match no rule instead of comparing them against default_action.
def audit_implementation(payload):
    for run in payload["observed_runs"]:
        expected = None
        for rule in payload["rules"]:
            if rule["min_input_ticks"] <= run["input_ticks"] <= rule["max_input_ticks"]:
                expected = rule["expected_action"]
                break
        if expected is None:
            continue
        if run["observed_action"] != expected:
            return {"status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
                    "witness_input_ticks": run["input_ticks"], "expected_action": expected,
                    "observed_action": run["observed_action"], "evidence": "OBSERVED_RUN_WITNESS"}
    return {"status": "NO_DIVERGENCE", "divergence_kind": "NO_DIVERGENCE",
            "witness_input_ticks": -1, "expected_action": "NONE", "observed_action": "NONE",
            "evidence": "NO_WITNESS_NO_FAULT"}
