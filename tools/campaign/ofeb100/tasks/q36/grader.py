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
}


if __name__ == "__main__":
    run_cases(__file__, EXPECTED, "reconcile_session")
