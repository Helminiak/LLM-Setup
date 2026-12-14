def schedule(request):
    decision = request["decision_time_ns"]
    pending = request["remaining_lots"]
    capacity = [0 for _ in request["bucket_starts_ns"]]
    allocation = capacity.copy()
    status = "forecast_missing"
    versions = sorted(
        request["forecasts"], key=lambda forecast: (forecast["event_time_ns"], forecast["revision"])
    )
    for version in reversed(versions):
        if version["recv_time_ns"] > decision:
            continue
        status = "forecast_stale"
        if version["event_time_ns"] >= decision - request["max_forecast_age_ns"]:
            rate = request["participation_bps"]
            capacity = [(lots * rate) // 10000 for lots in version["volume_lots"]]
            available = sum(capacity)
            if available <= pending:
                allocation = capacity.copy()
                pending -= available
            else:
                # Rank a remainder by counting the buckets with higher priority.
                scaled = [pending * weight for weight in capacity]
                allocation = [numerator // available for numerator in scaled]
                extras = pending - sum(allocation)
                priorities = [(numerator % available, -i) for i, numerator in enumerate(scaled)]
                if extras:
                    for i, priority in enumerate(priorities):
                        if sum(other > priority for other in priorities) < extras:
                            allocation[i] += 1
                pending = 0
            status = "shortfall" if pending else "complete"
        break

    return {
        "status": status,
        "capacity_lots": capacity,
        "scheduled_lots": allocation,
        "unscheduled_lots": pending,
    }
