from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases


EXPECTED = {
    "midnight_boundary_and_date_disagreement": {
        "resolved": [[1, 10, 20261212, 20261213], [2, 10, 20261212, 20261213],
                     [3, 11, 20261213, 20261213], [4, 11, 20261213, 20261213]],
        "unresolved_record_ids": [], "applied_record_ids": [2, 3, 4],
        "stale_market_record_ids": [1],
        "epochs": [[10, 1, 1, 99, 2], [11, 2, 1, 2, 2]],
        "emergency_active": True,
    },
    "authority_over_age": {
        "resolved": [[10, 20, 20261214, 20261214], [11, 20, 20261214, 20261214],
                     [12, 20, 20261214, 20261214]],
        "unresolved_record_ids": [], "applied_record_ids": [11, 12],
        "stale_market_record_ids": [10],
        "epochs": [[20, 4, 1, 3, 3]],
        "emergency_active": True,
    },
    "exact_age_is_fresh": {
        "resolved": [[20, 30, 20261215, 20261215], [21, 30, 20261215, 20261215],
                     [22, 30, 20261215, 20261215]],
        "unresolved_record_ids": [], "applied_record_ids": [20, 21, 22],
        "stale_market_record_ids": [],
        "epochs": [[30, 8, 5, 7, 3]],
        "emergency_active": True,
    },
    "epoch_restart_boundary": {
        "resolved": [[30, 40, 20261216, 20261216], [31, 40, 20261216, 20261216],
                     [32, 40, 20261216, 20261216], [33, 40, 20261216, 20261216]],
        "unresolved_record_ids": [], "applied_record_ids": [30, 31, 32, 33],
        "stale_market_record_ids": [],
        "epochs": [[40, 1, 10, 11, 2], [40, 2, 1, 2, 2]],
        "emergency_active": False,
    },
    "release_after_old_control": {
        "resolved": [[40, 50, 20261217, 20261217], [41, 50, 20261217, 20261217]],
        "unresolved_record_ids": [], "applied_record_ids": [40, 41],
        "stale_market_record_ids": [],
        "epochs": [[50, 9, 1, 2, 2]],
        "emergency_active": False,
    },
    "unmatched_record_excluded": {
        "resolved": [[70, 60, 20261218, 20261218]],
        "unresolved_record_ids": [71], "applied_record_ids": [71],
        "stale_market_record_ids": [70],
        "epochs": [[60, 1, 5, 5, 1]],
        "emergency_active": False,
    },
    "epoch_number_repeats_across_sessions": {
        "resolved": [[80, 80, 20261219, 20261219], [81, 81, 20261220, 20261220]],
        "unresolved_record_ids": [], "applied_record_ids": [80, 81],
        "stale_market_record_ids": [],
        "epochs": [[80, 3, 10, 10, 1], [81, 3, 1, 1, 1]],
        "emergency_active": False,
    },
    "control_order_tie_break": {
        "resolved": [[61, 70, 20261221, 20261221], [62, 70, 20261221, 20261221],
                     [63, 70, 20261221, 20261221], [64, 70, 20261221, 20261221]],
        "unresolved_record_ids": [], "applied_record_ids": [61, 62, 63, 64],
        "stale_market_record_ids": [],
        "epochs": [[70, 1, 1, 4, 4]],
        "emergency_active": True,
    },
    "empty_records": {
        "resolved": [], "unresolved_record_ids": [], "applied_record_ids": [],
        "stale_market_record_ids": [], "epochs": [], "emergency_active": False,
    },
    "empty_session_map": {
        "resolved": [], "unresolved_record_ids": [90, 91], "applied_record_ids": [91],
        "stale_market_record_ids": [90], "epochs": [], "emergency_active": False,
    },
    "control_recv_time_precedence": {"resolved": [[65, 71, 20261221, 20261221], [66, 71, 20261221, 20261221]], "unresolved_record_ids": [], "applied_record_ids": [65, 66], "stale_market_record_ids": [], "epochs": [[71, 1, 1, 2, 2]], "emergency_active": True},
    "age_uses_event_time_not_recv_time": {"resolved": [[73, 72, 20261222, 20261222]], "unresolved_record_ids": [], "applied_record_ids": [], "stale_market_record_ids": [73], "epochs": [[72, 1, 1, 1, 1]], "emergency_active": False},
    "session_resolution_uses_event_time": {"resolved": [[77, 75, 20261223, 20261223]], "unresolved_record_ids": [], "applied_record_ids": [77], "stale_market_record_ids": [], "epochs": [[75, 1, 1, 1, 1]], "emergency_active": False},
    "unresolved_emergency_control": {"resolved": [], "unresolved_record_ids": [79], "applied_record_ids": [79], "stale_market_record_ids": [], "epochs": [], "emergency_active": True},
    "resolved_control_then_unresolved_release": {"resolved": [[80, 79, 20261226, 20261226]], "unresolved_record_ids": [81], "applied_record_ids": [80, 81], "stale_market_record_ids": [], "epochs": [[79, 1, 1, 1, 1]], "emergency_active": False},
}


if __name__ == "__main__":
    run_cases(__file__, EXPECTED, "reconcile_session")
