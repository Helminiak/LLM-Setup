# violates: bucket_capacity


def schedule(request):
    decision = request["decision_time_ns"]
    remaining = request["remaining_lots"]
    bucket_count = len(request["bucket_starts_ns"])
    forecast = max(
        (row for row in request["forecasts"] if row["recv_time_ns"] <= decision),
        key=lambda row: (row["event_time_ns"], row["revision"]),
        default=None,
    )
    if forecast is None:
        status = "forecast_missing"
    elif decision - forecast["event_time_ns"] > request["max_forecast_age_ns"]:
        status = "forecast_stale"
    else:
        capacities = [
            (volume * request["participation_bps"] + 9999) // 10000
            for volume in forecast["volume_lots"]
        ]
        total_capacity = sum(capacities)
        target = min(remaining, total_capacity)
        allocated = [0] * bucket_count
        if total_capacity:
            remainders = []
            for index, capacity in enumerate(capacities):
                allocated[index], remainder = divmod(target * capacity, total_capacity)
                remainders.append(remainder)
            priority = sorted(range(bucket_count), key=lambda i: (-remainders[i], i))
            for index in priority[: target - sum(allocated)]:
                allocated[index] += 1
        return {
            "status": "complete" if target == remaining else "shortfall",
            "capacity_lots": capacities,
            "scheduled_lots": allocated,
            "unscheduled_lots": remaining - target,
        }
    return {
        "status": status,
        "capacity_lots": [0] * bucket_count,
        "scheduled_lots": [0] * bucket_count,
        "unscheduled_lots": remaining,
    }
