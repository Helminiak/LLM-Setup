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
}


if __name__ == "__main__":
    run_cases(__file__, EXPECTED, "assess_hypothesis")
