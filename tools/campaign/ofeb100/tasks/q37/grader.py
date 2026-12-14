from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases


EXPECTED = {
    "missing_downside": {
        "status": "PARTIAL_SUFFICIENCY", "decision": "ABSTAIN", "missing_quantity": "DOWNSIDE_LOSS_TICKS",
        "abstention_reason": "REQUIRED_DECISION_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "decision_basis": "NO_DECISION_FROM_PARTIAL_RECORD",
    },
    "missing_counterfactual_proxy_present": {
        "status": "PARTIAL_SUFFICIENCY", "decision": "ABSTAIN", "missing_quantity": "COUNTERFACTUAL_OUTCOME_TICKS",
        "abstention_reason": "REQUIRED_DECISION_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "decision_basis": "NO_DECISION_FROM_PARTIAL_RECORD",
    },
    "all_four_observed": {
        "status": "SUFFICIENT", "decision": "DECIDE", "missing_quantity": "NONE", "abstention_reason": "NONE",
        "proxy_policy": "NO_PROXY_SUBSTITUTION", "decision_basis": "DECISION_READY_FROM_ALL_QUANTITIES",
    },
    "multiple_missing_first_wins": {
        "status": "PARTIAL_SUFFICIENCY", "decision": "ABSTAIN", "missing_quantity": "BASELINE_RETURN_TICKS",
        "abstention_reason": "REQUIRED_DECISION_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "decision_basis": "NO_DECISION_FROM_PARTIAL_RECORD",
    },
    "contract_order_vs_alphabetical": {"status": "PARTIAL_SUFFICIENCY", "decision": "ABSTAIN", "missing_quantity": "UPSIDE_GAIN_TICKS", "abstention_reason": "REQUIRED_DECISION_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION", "decision_basis": "NO_DECISION_FROM_PARTIAL_RECORD"},
    "supplied_order_not_canonical": {"status": "PARTIAL_SUFFICIENCY", "decision": "ABSTAIN", "missing_quantity": "COUNTERFACTUAL_OUTCOME_TICKS", "abstention_reason": "REQUIRED_DECISION_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION", "decision_basis": "NO_DECISION_FROM_PARTIAL_RECORD"},
}


if __name__ == "__main__":
    run_cases(__file__, EXPECTED, "assess_sufficiency")
