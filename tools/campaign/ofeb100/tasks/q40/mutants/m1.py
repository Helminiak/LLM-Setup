# violates: position_reconciliation
def audit_suite(payload):
    expected = payload["initial_position_units"]
    for fill in payload["fills"]:
        expected += fill["delta_units"]
    for item in payload["implementations"]:
        if item["pass_mark"] == 1 and item["reported_trace"]:
            if item["reported_trace"][-1]["position_units"] != expected:
                return {"status": "FAULT_FOUND", "faulty_implementation_id": item["implementation_id"], "witness_step": len(payload["fills"]), "expected_position_units": expected, "reported_position_units": item["reported_trace"][-1]["position_units"], "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE"}
    return {"status": "NO_FAULT_WITNESS", "faulty_implementation_id": -1, "witness_step": -1, "expected_position_units": 0, "reported_position_units": 0, "fault_reason": "NO_PASS_RESULT_CONTRADICTS_RULE"}
