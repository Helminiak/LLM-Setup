# violates: failsafe_on_stale_or_unknown
# Sorts the rules by min_input_ticks before matching, replacing the contract's list-order
# first-match precedence with smallest-interval precedence.
def audit_implementation(payload):
    rules = sorted(payload["rules"], key=lambda rule: rule["min_input_ticks"])

    def stated_action(value):
        for rule in rules:
            if rule["min_input_ticks"] <= value <= rule["max_input_ticks"]:
                return rule["expected_action"]
        return payload["default_action"]

    for run in payload["observed_runs"]:
        expected = stated_action(run["input_ticks"])
        if run["observed_action"] != expected:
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
