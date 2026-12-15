from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases


EXPECTED = {
    "mid_trace_defect_final_value_matches": {
        "status": "FAULT_FOUND", "faulty_implementation_id": 202, "witness_step": 2,
        "expected_position_units": 7, "reported_position_units": 9,
        "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
    },
    "initial_position_boundary_defect": {
        "status": "FAULT_FOUND", "faulty_implementation_id": 302, "witness_step": 1,
        "expected_position_units": -2, "reported_position_units": 0,
        "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
    },
    "all_pass_marks_valid": {
        "status": "NO_FAULT_WITNESS", "faulty_implementation_id": -1, "witness_step": -1,
        "expected_position_units": 0, "reported_position_units": 0,
        "fault_reason": "NO_PASS_RESULT_CONTRADICTS_RULE",
    },
    "empty_event_sequence": {
        "status": "NO_FAULT_WITNESS", "faulty_implementation_id": -1, "witness_step": -1,
        "expected_position_units": 0, "reported_position_units": 0,
        "fault_reason": "NO_PASS_RESULT_CONTRADICTS_RULE",
    },
    "short_trace_missing_entry": {
        "status": "FAULT_FOUND", "faulty_implementation_id": 601, "witness_step": 2,
        "expected_position_units": 6, "reported_position_units": 0,
        "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
    },
    "extra_trace_entry": {
        "status": "FAULT_FOUND", "faulty_implementation_id": 701, "witness_step": 3,
        "expected_position_units": 0, "reported_position_units": 11,
        "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
    },
    "step_field_mismatch": {
        "status": "FAULT_FOUND", "faulty_implementation_id": 801, "witness_step": 2,
        "expected_position_units": 7, "reported_position_units": 7,
        "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
    },
    "two_faulty_input_order": {
        "status": "FAULT_FOUND", "faulty_implementation_id": 902, "witness_step": 2,
        "expected_position_units": 7, "reported_position_units": 9,
        "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
    },
    "empty_fills_nonempty_trace": {
        "status": "FAULT_FOUND", "faulty_implementation_id": 1001, "witness_step": 1,
        "expected_position_units": 0, "reported_position_units": 5,
        "fault_reason": "PASS_MARK_CONTRADICTS_STEP_RULE",
    },
}


if __name__ == "__main__":
    run_cases(__file__, EXPECTED, "audit_suite")
