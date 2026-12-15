from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases


EXPECTED = {
    "inclusive_boundary_divergence": {
        "status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
        "witness_input_ticks": 8, "expected_action": "ENTER_LONG", "observed_action": "HOLD",
        "evidence": "OBSERVED_RUN_WITNESS",
    },
    "interior_divergence": {
        "status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
        "witness_input_ticks": 9, "expected_action": "ENTER_LONG", "observed_action": "EXIT_LONG",
        "evidence": "OBSERVED_RUN_WITNESS",
    },
    "first_witness_wins": {
        "status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
        "witness_input_ticks": 4, "expected_action": "ENTER_LONG", "observed_action": "EXIT_LONG",
        "evidence": "OBSERVED_RUN_WITNESS",
    },
    "no_witness_no_fault": {
        "status": "NO_DIVERGENCE", "divergence_kind": "NO_DIVERGENCE",
        "witness_input_ticks": -1, "expected_action": "NONE", "observed_action": "NONE",
        "evidence": "NO_WITNESS_NO_FAULT",
    },
    "empty_observed_runs": {
        "status": "NO_DIVERGENCE", "divergence_kind": "NO_DIVERGENCE",
        "witness_input_ticks": -1, "expected_action": "NONE", "observed_action": "NONE",
        "evidence": "NO_WITNESS_NO_FAULT",
    },
    "overlapping_rules_first_match": {
        "status": "NO_DIVERGENCE", "divergence_kind": "NO_DIVERGENCE",
        "witness_input_ticks": -1, "expected_action": "NONE", "observed_action": "NONE",
        "evidence": "NO_WITNESS_NO_FAULT",
    },
    "default_domain_mismatch": {
        "status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
        "witness_input_ticks": -3, "expected_action": "ENTER_LONG", "observed_action": "NONE",
        "evidence": "OBSERVED_RUN_WITNESS",
    },
    "no_witness_marker_zero": {
        "status": "NO_DIVERGENCE", "divergence_kind": "NO_DIVERGENCE",
        "witness_input_ticks": -1, "expected_action": "NONE", "observed_action": "NONE",
        "evidence": "NO_WITNESS_NO_FAULT",
    },
    "mismatch_expected_hold": {
        "status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
        "witness_input_ticks": 2, "expected_action": "HOLD", "observed_action": "ENTER_LONG",
        "evidence": "OBSERVED_RUN_WITNESS",
    },
    "mismatch_default_none": {
        "status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
        "witness_input_ticks": 9, "expected_action": "NONE", "observed_action": "HOLD",
        "evidence": "OBSERVED_RUN_WITNESS",
    },
    "mismatch_marker_zero": {
        "status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
        "witness_input_ticks": 2, "expected_action": "ENTER_LONG", "observed_action": "HOLD",
        "evidence": "OBSERVED_RUN_WITNESS",
    },
    "unsorted_overlapping_rules": {
        "status": "DIVERGENCE_FOUND", "divergence_kind": "CONTRACT_OUTPUT_MISMATCH",
        "witness_input_ticks": 0, "expected_action": "ENTER_LONG", "observed_action": "HOLD",
        "evidence": "OBSERVED_RUN_WITNESS",
    },
    "boundary_outside_lower": {
        "status": "NO_DIVERGENCE", "divergence_kind": "NO_DIVERGENCE",
        "witness_input_ticks": -1, "expected_action": "NONE", "observed_action": "NONE",
        "evidence": "NO_WITNESS_NO_FAULT",
    },
    "empty_observed_runs_marker_zero": {
        "status": "NO_DIVERGENCE", "divergence_kind": "NO_DIVERGENCE",
        "witness_input_ticks": -1, "expected_action": "NONE", "observed_action": "NONE",
        "evidence": "NO_WITNESS_NO_FAULT",
    },
    "last_rule_upper_plus_one_uses_default": {
        "status": "NO_DIVERGENCE", "divergence_kind": "NO_DIVERGENCE",
        "witness_input_ticks": -1, "expected_action": "NONE", "observed_action": "NONE",
        "evidence": "NO_WITNESS_NO_FAULT",
    },
}


if __name__ == "__main__":
    run_cases(__file__, EXPECTED, "audit_implementation")
