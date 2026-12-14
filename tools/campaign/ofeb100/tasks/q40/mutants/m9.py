# violates: position_reconciliation
def audit_suite(payload):
    expected = []
    position = payload["initial_position_units"]
    for fill in payload["fills"]:
        position += fill["delta_units"]
        expected.append(position)
    if not expected:
        return {
            "status": "NO_FAULT_WITNESS",
            "faulty_implementation_id": -1,
            "witness_step": -1,
            "expected_position_units": 0,
            "reported_position_units": 0,
            "fault_reason": "NO_PASS_RESULT_CONTRADICTS_RULE",
        }
    for implementation in payload["implementations"]:
        if implementation["pass_mark"] != 1:
            continue
        trace = implementation["reported_trace"]
        for index, want in enumerate(expected):
            if index >= len(trace):
                return {
                    "status": "FAULT_FOUND",
                    "faulty_implementation_id": implementation["implementation_id"],
                    "witness_step": index + 1,
                    "expected_position_units": want,
                    "reported_position_units": 0,
                    "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
                }
            entry = trace[index]
            if entry["step"] != index + 1 or entry["position_units"] != want:
                return {
                    "status": "FAULT_FOUND",
                    "faulty_implementation_id": implementation["implementation_id"],
                    "witness_step": index + 1,
                    "expected_position_units": want,
                    "reported_position_units": entry["position_units"],
                    "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
                }
        if len(trace) > len(expected):
            extra = trace[len(expected)]
            return {
                "status": "FAULT_FOUND",
                "faulty_implementation_id": implementation["implementation_id"],
                "witness_step": len(expected) + 1,
                "expected_position_units": 0,
                "reported_position_units": extra["position_units"],
                "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
            }
    return {
        "status": "NO_FAULT_WITNESS",
        "faulty_implementation_id": -1,
        "witness_step": -1,
        "expected_position_units": 0,
        "reported_position_units": 0,
        "fault_reason": "NO_PASS_RESULT_CONTRADICTS_RULE",
    }
