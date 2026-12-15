# violates: failsafe_on_stale_or_unknown
LEGS = ("outright", "calendar_spread")
TICK_CENTS = {"outright": 1250, "calendar_spread": 250}


def _closed(code):
    return {
        "status": code,
        "sent": [],
        "refused": [],
        "final_positions": {"outright": 0, "calendar_spread": 0},
        "gross_cents": 0,
        "limit_cents": 0,
    }


def _gross(positions, marks):
    total = 0
    for leg in LEGS:
        total += abs(positions[leg]) * marks[leg] * TICK_CENTS[leg]
    return total


def _screen(packet):
    limits = packet["limits"]
    state = packet["state"]
    marks = packet["marks"]
    start = packet["positions"]
    orders = packet["orders"]

    limit = limits.get("max_gross_cents")
    if limit is None or limit < 0:
        return _closed("invalid")
    if state != "known" and state != "unknown":
        return _closed("invalid")
    for leg in LEGS:
        if marks.get(leg) is None or marks[leg] <= 0:
            return _closed("invalid")
        if start.get(leg) is None:
            return _closed("invalid")
    seqs = set()
    for order in orders:
        if order["seq"] <= 0 or order["seq"] in seqs:
            return _closed("invalid")
        if order["qty"] == 0 or order["leg"] not in LEGS:
            return _closed("invalid")
        seqs.add(order["seq"])

    if state == "unknown":
        return _closed("risk_unknown")

    positions = {leg: start[leg] for leg in LEGS}
    sent = []
    refused = []
    for order in sorted(orders, key=lambda row: row["seq"]):
        leg = order["leg"]
        qty = order["qty"]
        proposed = {k: positions[k] for k in LEGS}
        proposed[leg] += qty
        reduces = abs(proposed[leg]) < abs(positions[leg])
        if reduces or _gross(proposed, marks) <= limit:
            positions = proposed
            sent.append([order["seq"], leg, qty])
        else:
            refused.append([order["seq"], "exposure_limit"])

    return {
        "status": "ok",
        "sent": sent,
        "refused": refused,
        "final_positions": {"outright": positions["outright"],
                            "calendar_spread": positions["calendar_spread"]},
        "gross_cents": _gross(positions, marks),
        "limit_cents": limit,
    }


def screen(packet):
    result = _screen(packet)
    if result["status"] == "invalid":
        start = packet.get("positions", {})
        result["final_positions"] = {
            "outright": start.get("outright", 0),
            "calendar_spread": start.get("calendar_spread", 0),
        }
    return result
