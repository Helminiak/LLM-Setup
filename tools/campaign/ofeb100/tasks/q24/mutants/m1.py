# violates: completed_profile_authority
"""Mutation of the Q24 contract."""

def classify(trade, profile):
    if trade is None or profile is None:
        return None, None
    low, high = profile["value_area_ticks"]
    price = trade["price_ticks"]
    if price < low:
        return "below", price - low
    if price > high:
        return "above", price - high
    return "inside", 0


def locate(payload):
    cutoff = payload["decision_time_ns"]

    def available(row):
        return row["event_time_ns"] <= cutoff and row["recv_time_ns"] <= cutoff

    trade = payload["trade"]
    if trade is not None and (
        trade["session"] != payload["current_session"] or not available(trade)
    ):
        trade = None

    completed = None
    display = None
    display_key = None
    for profile in payload["profiles"]:
        if not available(profile):
            continue
        if profile["kind"] == "completed" and profile["session"] == payload["prior_session"]:
            if completed is None or profile["revision"] > completed["revision"]:
                completed = profile
        if profile["kind"] == "developing" and profile["session"] == payload["current_session"]:
            key = profile["event_time_ns"], profile["recv_time_ns"], profile["revision"]
            if display_key is None or key > display_key:
                display, display_key = profile, key

    if display is not None and (completed is None or display["event_time_ns"] > completed["event_time_ns"]):
        completed = display
    location, distance = classify(trade, completed)
    display_location, _ = classify(trade, display)

    if trade is None:
        status = "missing_trade"
    elif completed is None:
        status = "missing_completed_profile"
    else:
        status = "classified"

    if location is None or display_location is None:
        comparison = "unavailable"
    else:
        comparison = "agree" if location == display_location else "disagree"

    return {
        "status": status,
        "authoritative_revision": completed["revision"] if completed else None,
        "value_area_ticks": list(completed["value_area_ticks"]) if completed else None,
        "location": location,
        "distance_ticks": distance,
        "display_location": display_location,
        "comparison": comparison,
    }
