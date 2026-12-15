# violates: failsafe_on_stale_or_unknown
# Widens the final rule's upper endpoint by one tick, so an input at
# max_input_ticks + 1 is claimed by the rule instead of default_action.
def audit_implementation(payload):
    rules = payload["rules"]
    last = len(rules) - 1
    def stated_action(value):
        for i, rule in enumerate(rules):
            hi = rule["max_input_ticks"] + (1 if i == last else 0)
            if rule["min_input_ticks"] <= value <= hi:
                return rule["expected_action"]
        return payload["default_action"]
    for run in payload["observed_runs"]:
        expected = stated_action(run["input_ticks"])
        if run["observed_action"] != expected:
            return {"status":"DIVERGENCE_FOUND","divergence_kind":"CONTRACT_OUTPUT_MISMATCH","witness_input_ticks":run["input_ticks"],"expected_action":expected,"observed_action":run["observed_action"],"evidence":"OBSERVED_RUN_WITNESS"}
    return {"status":"NO_DIVERGENCE","divergence_kind":"NO_DIVERGENCE","witness_input_ticks":-1,"expected_action":"NONE","observed_action":"NONE","evidence":"NO_WITNESS_NO_FAULT"}
