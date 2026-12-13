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
        if len(trace) != len(expected):
            step = len(expected) + 1 if len(trace) > len(expected) else len(trace) + 1
            want = expected[step - 1] if step <= len(expected) else 0
            got = trace[step - 1]["position_units"] if step <= len(trace) else 0
            return {
                "status": "FAULT_FOUND",
                "faulty_implementation_id": item["implementation_id"],
                "witness_step": step,
                "expected_position_units": want,
                "reported_position_units": got,
                "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
            }
        for step, (entry, want) in enumerate(zip(trace, expected), 1):
            if entry["step"] != step or entry["position_units"] != want:
                return {
                    "status": "FAULT_FOUND",
                    "faulty_implementation_id": item["implementation_id"],
                    "witness_step": step,
                    "expected_position_units": want,
                    "reported_position_units": entry["position_units"],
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
