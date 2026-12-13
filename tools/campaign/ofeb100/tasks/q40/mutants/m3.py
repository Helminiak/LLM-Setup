# violates: deterministic_limits
def audit_suite(payload):
    for item in payload["implementations"]:
        if item["pass_mark"] == 1:
            return {"status": "FAULT_FOUND", "faulty_implementation_id": item["implementation_id"], "witness_step": 1, "expected_position_units": payload["initial_position_units"], "reported_position_units": payload["initial_position_units"], "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE"}
    return {"status": "NO_FAULT_WITNESS", "faulty_implementation_id": -1, "witness_step": -1, "expected_position_units": 0, "reported_position_units": 0, "fault_reason": "NO_PASS_RESULT_CONTRADICTS_RULE"}
