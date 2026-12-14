from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases


EXPECTED = {
    "out_of_order_correction": {"final": [[7, 2, 105], [8, 1, 210], [9, 1, 300]], "duplicate_count": 1, "corrections_applied": 1, "gap_sequences": [], "gap_status": "NO_GAP"},
    "unresolved_gap_and_replay": {"final": [[1, 2, 505], [2, 1, 220]], "duplicate_count": 1, "corrections_applied": 1, "gap_sequences": [201], "gap_status": "UNRESOLVED_GAP"},
    "late_packet_closes_gap": {"final": [[3, 1, 330], [4, 1, 440], [5, 1, 550]], "duplicate_count": 0, "corrections_applied": 0, "gap_sequences": [], "gap_status": "NO_GAP"},
    "empty_range": {"final": [], "duplicate_count": 0, "corrections_applied": 0, "gap_sequences": [], "gap_status": "NO_GAP"},
    "equal_revision_correction_rejected": {"final": [[1, 1, 100]], "duplicate_count": 0, "corrections_applied": 0, "gap_sequences": [], "gap_status": "NO_GAP"},
    "stale_revision_correction_rejected": {"final": [[1, 2, 200]], "duplicate_count": 0, "corrections_applied": 0, "gap_sequences": [], "gap_status": "NO_GAP"},
    "higher_revision_non_authoritative_rejected": {"final": [[1, 1, 100]], "duplicate_count": 0, "corrections_applied": 0, "gap_sequences": [], "gap_status": "NO_GAP"},
    "higher_revision_observation_rejected": {"final": [[1, 1, 100]], "duplicate_count": 0, "corrections_applied": 0, "gap_sequences": [], "gap_status": "NO_GAP"},
    "multiple_distinct_corrections": {"final": [[1, 3, 108]], "duplicate_count": 0, "corrections_applied": 1, "gap_sequences": [], "gap_status": "NO_GAP"},
    "replay_modified_packet_blocked": {"final": [[1, 2, 140]], "duplicate_count": 1, "corrections_applied": 1, "gap_sequences": [], "gap_status": "NO_GAP"},
    "modified_replay_observation_blocked": {"final": [[2, 2, 80]], "duplicate_count": 1, "corrections_applied": 1, "gap_sequences": [], "gap_status": "NO_GAP"},
    "leading_gap_start_sequence": {"final": [[1, 1, 10], [2, 1, 20]], "duplicate_count": 0, "corrections_applied": 0, "gap_sequences": [100, 101], "gap_status": "UNRESOLVED_GAP"},
    "correction_before_observation": {"final": [[5, 1, 10]], "duplicate_count": 0, "corrections_applied": 1, "gap_sequences": [], "gap_status": "NO_GAP"},
}


if __name__ == "__main__":
    run_cases(__file__, EXPECTED, "reconcile_feed")
