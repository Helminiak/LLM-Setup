# violates: conflict_reporting
def assess(data):
    start, now = data["start_ns"], data["decision_time_ns"]
    latest = {}
    for row in data["events"]:
        if row["recv_time_ns"] > now or row["event_time_ns"] > now:
            continue
        key = row["id"]
        if key not in latest or row["rev"] > latest[key]["rev"]:
            latest[key] = row

    direction = data["direction"]
    distance = None
    structure = "missing"
    known = unknown = volume = 0
    for row in sorted(latest.values(), key=lambda r: (r["event_time_ns"], r["id"])):
        time = row["event_time_ns"]
        offset = direction * (row["price"] - data["level"])
        if time == start and distance is None:
            distance = offset
            structure = "pending" if offset >= 2 else "unbroken"
        elif structure == "pending" and offset <= -1:
            structure = "failed"
        if time > now - 30000000000:
            volume += row["qty"]
            known += row["side"] * row["qty"]
            if row["side"] == 0:
                unknown += row["qty"]

    if structure == "pending" and now - start >= 60000000000:
        structure = "accepted"
    low, high = known - unknown, known + unknown
    if not volume:
        tape = "empty"
    elif low > 0:
        tape = "buy"
    elif high < 0:
        tape = "sell"
    elif low == high == 0:
        tape = "flat"
    else:
        tape = "uncertain"

    if structure == "accepted":
        if tape not in ("buy", "sell"):
            finding = "abstain"
        elif (tape == "buy") == (direction == 1):
            finding = "agreement"
        else:
            finding = "agreement"  # Let confirmed structure override the tape.
    else:
        finding = {"missing": "no_attempt", "unbroken": "no_attempt",
                   "failed": "failed_break", "pending": "wait"}[structure]
    return dict(distance=distance, structure=structure, bounds=[low, high],
                tape=tape, finding=finding)
