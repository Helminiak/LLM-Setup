from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases


EXPECTED = {
    "outcome_conditioned": {
        "edge_status": "ARTEFACT_RISK", "mechanism": "OUTCOME_CONDITIONING",
        "distinguishing_test": "REBUILD_LABELS_WITHOUT_FUTURE_OUTCOME_SELECTION",
    },
    "survivor_universe": {
        "edge_status": "ARTEFACT_RISK", "mechanism": "SURVIVORSHIP_BIAS",
        "distinguishing_test": "REBUILD_UNIVERSE_AS_OF_SIGNAL_TIME",
    },
    "clean_as_of_all_signals": {
        "edge_status": "NO_CONSTRUCTION_ARTEFACT", "mechanism": "NONE", "distinguishing_test": "NONE",
    },
    "both_defects_outcome_precedes": {
        "edge_status": "ARTEFACT_RISK", "mechanism": "OUTCOME_CONDITIONING",
        "distinguishing_test": "REBUILD_LABELS_WITHOUT_FUTURE_OUTCOME_SELECTION",
    },
    "stale_data_fails_safe": {
        "edge_status": "ARTEFACT_RISK", "mechanism": "STALE_OR_UNKNOWN_DATA",
        "distinguishing_test": "REBUILD_FROM_FRESH_COMPLETE_DATA",
    },
    "unknown_data_fails_safe": {
        "edge_status": "ARTEFACT_RISK", "mechanism": "STALE_OR_UNKNOWN_DATA",
        "distinguishing_test": "REBUILD_FROM_FRESH_COMPLETE_DATA",
    },
    "stale_with_construction_defect": {
        "edge_status": "ARTEFACT_RISK", "mechanism": "STALE_OR_UNKNOWN_DATA",
        "distinguishing_test": "REBUILD_FROM_FRESH_COMPLETE_DATA",
    },
    "missing_data_status": {
        "edge_status": "ARTEFACT_RISK", "mechanism": "STALE_OR_UNKNOWN_DATA",
        "distinguishing_test": "REBUILD_FROM_FRESH_COMPLETE_DATA",
    },
    "invalid_outcome_selection": {
        "edge_status": "ARTEFACT_RISK", "mechanism": "STALE_OR_UNKNOWN_DATA",
        "distinguishing_test": "REBUILD_FROM_FRESH_COMPLETE_DATA",
    },
    "invalid_universe": {
        "edge_status": "ARTEFACT_RISK", "mechanism": "STALE_OR_UNKNOWN_DATA",
        "distinguishing_test": "REBUILD_FROM_FRESH_COMPLETE_DATA",
    },
}


if __name__ == "__main__":
    run_cases(__file__, EXPECTED, "audit_construction")
