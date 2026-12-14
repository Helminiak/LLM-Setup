# violates: position_reconciliation
def audit_suite(payload):
    expected = []
    position = 0
    for fill in payload["fills"]:
        position += fill["delta_units"]
        expected.append(position)
    for item in payload["implementations"]:
        if item["pass_mark"] == 1:
            for index, want in enumerate(expected):
                if index >= len(item["reported_trace"]):
                    break
                if item["reported_trace"][index]["position_units"] != want:
                    return {"status": "FAULT_FOUND", "faulty_implementation_id": item["implementation_id"], "witness_step": index + 1, "expected_position_units": want, "reported_position_units": item["reported_trace"][index]["position_units"], "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE"}
    return {"status": "NO_FAULT_WITNESS", "faulty_implementation_id": -1, "witness_step": -1, "expected_position_units": 0, "reported_position_units": 0, "fault_reason": "NO_PASS_RESULT_CONTRADICTS_RULE"}
