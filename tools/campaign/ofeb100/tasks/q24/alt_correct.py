from operator import itemgetter


def locate(payload):
    cutoff = payload["decision_time_ns"]
    current = payload["current_session"]
    prior = payload["prior_session"]
    eligible = [
        row for row in payload["profiles"]
        if max(row["event_time_ns"], row["recv_time_ns"]) <= cutoff
    ]
    canonical = max(
        (row for row in eligible if (row["kind"], row["session"]) == ("completed", prior)),
        key=itemgetter("revision"),
        default=None,
    )
    preview = max(
        (row for row in eligible if (row["kind"], row["session"]) == ("developing", current)),
        key=itemgetter("event_time_ns", "recv_time_ns", "revision"),
        default=None,
    )

    trade = payload["trade"]
    price = None
    if trade and trade["session"] == current:
        if max(trade["event_time_ns"], trade["recv_time_ns"]) <= cutoff:
            price = trade["price_ticks"]

    def distance_from(profile):
        if price is None or profile is None:
            return None
        low, high = profile["value_area_ticks"]
        closest = min(max(price, low), high)
        return price - closest

    def location_at(distance):
        if distance is None:
            return None
        if distance == 0:
            return "inside"
        return "above" if distance > 0 else "below"

    distance = distance_from(canonical)
    location = location_at(distance)
    display_location = location_at(distance_from(preview))
    comparison = "unavailable"
    if location is not None and display_location is not None:
        comparison = "agree" if location == display_location else "disagree"

    status = "classified"
    if canonical is None:
        status = "missing_completed_profile"
    if price is None:
        status = "missing_trade"

    return dict(
        status=status,
        authoritative_revision=canonical["revision"] if canonical else None,
        value_area_ticks=canonical["value_area_ticks"] if canonical else None,
        location=location,
        distance_ticks=distance,
        display_location=display_location,
        comparison=comparison,
    )
