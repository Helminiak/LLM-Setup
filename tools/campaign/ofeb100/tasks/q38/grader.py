from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases


EXPECTED = {
    "all_eligible_required": {
        "status": "ANSWERED", "required_population": "ALL_ELIGIBLE_EVENTS", "answer": "NO_ASSOCIATION",
        "other_population": "SIGNAL_TRIGGERED_EVENTS", "other_conclusion": "POSITIVE_ASSOCIATION",
        "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
    },
    "signal_triggered_required": {
        "status": "ANSWERED", "required_population": "SIGNAL_TRIGGERED_EVENTS", "answer": "POSITIVE_ASSOCIATION",
        "other_population": "ALL_ELIGIBLE_EVENTS", "other_conclusion": "NO_ASSOCIATION",
        "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
    },
    "required_analysis_missing": {
        "status": "ABSTAIN", "required_population": "ALL_ELIGIBLE_EVENTS", "answer": "NONE",
        "other_population": "NONE", "other_conclusion": "NONE",
        "population_policy": "NO_POPULATION_SUBSTITUTION",
        "abstention_reason": "REQUIRED_POPULATION_ANALYSIS_UNOBSERVED",
    },
    "reverse_order_same_record": {
        "status": "ANSWERED", "required_population": "ALL_ELIGIBLE_EVENTS", "answer": "NO_ASSOCIATION",
        "other_population": "SIGNAL_TRIGGERED_EVENTS", "other_conclusion": "POSITIVE_ASSOCIATION",
        "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
    },
    "signal_triggered_absent": {
        "status": "ABSTAIN", "required_population": "SIGNAL_TRIGGERED_EVENTS", "answer": "NONE",
        "other_population": "NONE", "other_conclusion": "NONE",
        "population_policy": "NO_POPULATION_SUBSTITUTION",
        "abstention_reason": "REQUIRED_POPULATION_ANALYSIS_UNOBSERVED",
    },
    "single_required_only": {
        "status": "ANSWERED", "required_population": "ALL_ELIGIBLE_EVENTS", "answer": "NO_ASSOCIATION",
        "other_population": "NONE", "other_conclusion": "NONE",
        "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
    },
    "duplicate_required_population": {
        "status": "ABSTAIN", "required_population": "ALL_ELIGIBLE_EVENTS", "answer": "NONE",
        "other_population": "NONE", "other_conclusion": "NONE",
        "population_policy": "NO_POPULATION_SUBSTITUTION",
        "abstention_reason": "REQUIRED_POPULATION_ANALYSIS_UNOBSERVED",
    },
    "negative_association_requested": {
        "status": "ANSWERED", "required_population": "SIGNAL_TRIGGERED_EVENTS",
        "answer": "NEGATIVE_ASSOCIATION",
        "other_population": "ALL_ELIGIBLE_EVENTS", "other_conclusion": "NO_ASSOCIATION",
        "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
    },
}


if __name__ == "__main__":
    run_cases(__file__, EXPECTED, "resolve_population")
