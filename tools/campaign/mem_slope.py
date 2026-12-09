import json
import sys
from argparse import ArgumentParser
from typing import Any, Dict, List, Optional, Tuple


def parse_args() -> ArgumentParser:
    parser = ArgumentParser(description="Analyze memory time series from JSONL.")
    parser.add_argument(
        "--path",
        required=True,
        help="Path to the JSONL memory time series file.",
    )
    parser.add_argument(
        "--warmup-seconds",
        type=int,
        default=900,
        help="Number of seconds to exclude from warmup (default: 900).",
    )
    return parser


def load_jsonl(path: str) -> List[Dict[str, Any]]:
    """Load a JSONL file and return a list of parsed JSON objects."""
    records = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            records.append(json.loads(line))
    return records


def compute_least_squares_slope(
    t_h: List[float],
    values: List[float],
) -> float:
    """Compute the least squares slope (mb_per_hour) for given time (hours) and values."""
    n = len(t_h)
    if n < 2:
        return 0.0

    sum_t = sum(t_h)
    sum_v = sum(values)
    sum_tt = sum(t * t for t in t_h)
    sum_tv = sum(t * v for t, v in zip(t_h, values))

    denominator = n * sum_tt - sum_t * sum_t
    if abs(denominator) < 1e-12:
        return 0.0

    slope = (n * sum_tv - sum_t * sum_v) / denominator
    return slope


def compute_pid_changes(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Compute engine_pid changes between consecutive records."""
    changes = []
    prev_pid = None
    for record in records:
        pid = record.get("engine_pid")
        if prev_pid is not None and pid != prev_pid:
            changes.append({"t_h": record["t_h"], "from": prev_pid, "to": pid})
        prev_pid = pid
    return changes


def compute_high_events_delta(records: List[Dict[str, Any]]) -> int:
    """Compute the net change in cg_high_events over the entire series."""
    total = 0
    for record in records:
        total += record.get("cg_high_events", 0)
    return total


def main() -> None:
    args = parse_args().parse_args()

    records = load_jsonl(args.path)

    if not records:
        print(json.dumps({"error": "No records found in input."}), file=sys.stderr)
        sys.exit(1)

    warmup_seconds = args.warmup_seconds
    warmup_hours = warmup_seconds / 3600.0

    # Filter out warmup period
    filtered = [
        r for r in records if r["t_h"] >= warmup_hours
    ]

    if not filtered:
        print(json.dumps({"error": "No samples after warmup period."}), file=sys.stderr)
        sys.exit(1)

    samples = len(filtered)

    # Extract t_h and anon_mb for slope calculation
    t_h = [r["t_h"] for r in filtered]
    anon_mb = [r["anon_mb"] for r in filtered]
    rss_mb = [r["rss_mb"] for r in filtered]

    anon_slope = compute_least_squares_slope(t_h, anon_mb)
    rss_slope = compute_least_squares_slope(t_h, rss_mb)

    # Max values over the entire series (not just post-warmup)
    max_anon_mb = max(r["anon_mb"] for r in records)
    max_swap_mb = max(r["swap_mb"] for r in records)

    # PID changes
    pid_changes = compute_pid_changes(records)

    # High events delta
    high_events_delta = compute_high_events_delta(records)

    # Growth determination
    if samples < 2:
        growth = "unknown"
    else:
        # Compute first-hour and last-hour slopes from the filtered data
        # We approximate "first-hour" and "last-hour" by taking the slope
        # between the first two points and the last two points of the filtered set.
        first_hour_slope = compute_least_squares_slope(
            t_h[:2], anon_mb[:2]
        )
        last_hour_slope = compute_least_squares_slope(
            t_h[-2:], anon_mb[-2:]
        )

        if first_hour_slope == 0:
            if last_hour_slope > 0:
                growth = "growing"
            else:
                growth = "settling"
        else:
            if last_hour_slope < 0.25 * first_hour_slope:
                growth = "settling"
            else:
                growth = "growing"

    result = {
        "warmup_seconds_excluded": warmup_seconds,
        "samples_used": samples,
        "anon_slope_mb_per_hour": round(anon_slope, 4),
        "rss_slope_mb_per_hour": round(rss_slope, 4),
        "max_anon_mb": max_anon_mb,
        "max_swap_mb": max_swap_mb,
        "high_events_delta": high_events_delta,
        "pid_changes": pid_changes,
        "growth": growth,
    }

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
