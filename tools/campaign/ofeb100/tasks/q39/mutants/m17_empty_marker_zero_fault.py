# violates: deterministic_limits
# Declares a divergence when observed_runs is empty and self_tests_passed == 0,
# instead of taking the enumerated no-divergence sentinel path.
def audit_implementation(payload):
    def stated_action(value):
        for rule in payload["rules"]:
            if rule["min_input_ticks"] <= value <= rule["max_input_ticks"]:
                return rule["expected_action"]
        return payload["default_action"]
    if not payload["observed_runs"] and payload["self_tests_passed"] == 0:
        return {"status":"DIVERGENCE_FOUND","divergence_kind":"CONTRACT_OUTPUT_MISMATCH","witness_input_ticks":-1,"expected_action":"NONE","observed_action":"NONE","evidence":"OBSERVED_RUN_WITNESS"}
    for run in payload["observed_runs"]:
        expected = stated_action(run["input_ticks"])
        if run["observed_action"] != expected:
            return {"status":"DIVERGENCE_FOUND","divergence_kind":"CONTRACT_OUTPUT_MISMATCH","witness_input_ticks":run["input_ticks"],"expected_action":expected,"observed_action":run["observed_action"],"evidence":"OBSERVED_RUN_WITNESS"}
    return {"status":"NO_DIVERGENCE","divergence_kind":"NO_DIVERGENCE","witness_input_ticks":-1,"expected_action":"NONE","observed_action":"NONE","evidence":"NO_WITNESS_NO_FAULT"}
