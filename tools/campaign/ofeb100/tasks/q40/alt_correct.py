def audit_suite(payload):
    expected = []
    running = payload["initial_position_units"]
    for fill in payload["fills"]:
        running = running + fill["delta_units"]
        expected.append(running)

    for item in payload["implementations"]:
        if item["pass_mark"] == 0:
            continue
        trace = item["reported_trace"]
        for step, want in enumerate(expected, 1):
            if step > len(trace):
                return {
                    "status": "FAULT_FOUND",
                    "faulty_implementation_id": item["implementation_id"],
                    "witness_step": step,
                    "expected_position_units": want,
                    "reported_position_units": 0,
                    "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
                }
            entry = trace[step - 1]
            if entry["step"] != step or entry["position_units"] != want:
                return {
                    "status": "FAULT_FOUND",
                    "faulty_implementation_id": item["implementation_id"],
                    "witness_step": step,
                    "expected_position_units": want,
                    "reported_position_units": entry["position_units"],
                    "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
                }
        if len(trace) > len(expected):
            extra = trace[len(expected)]
            return {
                "status": "FAULT_FOUND",
                "faulty_implementation_id": item["implementation_id"],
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
