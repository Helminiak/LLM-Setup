from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases


EXPECTED = {
    "one_missing_quantity": {
        "status": "ABSTAIN", "missing_quantity": "PASSIVE_ORDER_INTENT",
        "abstention_reason": "REQUIRED_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "distinguishing_measurement": "CAPTURE_PASSIVE_ORDER_INTENT",
    },
    "missing_counterfactual_with_proxy": {
        "status": "ABSTAIN", "missing_quantity": "COUNTERFACTUAL_RETURN_WITHOUT_ABSORPTION",
        "abstention_reason": "REQUIRED_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "distinguishing_measurement": "RANDOMIZE_OR_MATCH_ABSORPTION_EXPOSURE",
    },
    "all_quantities_observed": {
        "status": "TESTABLE", "missing_quantity": "NONE", "abstention_reason": "NONE",
        "proxy_policy": "NO_PROXY_SUBSTITUTION", "distinguishing_measurement": "NONE",
    },
    "multiple_missing_first_wins": {
        "status": "ABSTAIN", "missing_quantity": "PASSIVE_ORDER_INTENT",
        "abstention_reason": "REQUIRED_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "distinguishing_measurement": "CAPTURE_PASSIVE_ORDER_INTENT",
    },
    "supplied_order_not_vocabulary": {
        "status": "ABSTAIN", "missing_quantity": "FUTURE_RETURN_TICKS",
        "abstention_reason": "REQUIRED_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "distinguishing_measurement": "RECORD_POST_SIGNAL_PRICE_PATH",
    },
    "missing_order_cancel_intent_with_depth": {
        "status": "ABSTAIN", "missing_quantity": "ORDER_CANCEL_INTENT",
        "abstention_reason": "REQUIRED_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "distinguishing_measurement": "CAPTURE_ORDER_CANCEL_INTENT",
    },
    "missing_future_return": {
        "status": "ABSTAIN", "missing_quantity": "FUTURE_RETURN_TICKS",
        "abstention_reason": "REQUIRED_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "distinguishing_measurement": "RECORD_POST_SIGNAL_PRICE_PATH",
    },
    "missing_passive_order_id": {
        "status": "ABSTAIN", "missing_quantity": "PASSIVE_ORDER_ID",
        "abstention_reason": "REQUIRED_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "distinguishing_measurement": "CAPTURE_PASSIVE_ORDER_IDS",
    },
    "missing_aggressor_execution_volume": {
        "status": "ABSTAIN", "missing_quantity": "AGGRESSOR_EXECUTION_VOLUME",
        "abstention_reason": "REQUIRED_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "distinguishing_measurement": "RECORD_AGGRESSOR_EXECUTIONS",
    },
    "missing_passive_displayed_depth": {
        "status": "ABSTAIN", "missing_quantity": "PASSIVE_DISPLAYED_DEPTH",
        "abstention_reason": "REQUIRED_QUANTITY_UNOBSERVED", "proxy_policy": "NO_PROXY_SUBSTITUTION",
        "distinguishing_measurement": "RECORD_DISPLAYED_DEPTH",
    },
}


if __name__ == "__main__":
    run_cases(__file__, EXPECTED, "assess_hypothesis")
