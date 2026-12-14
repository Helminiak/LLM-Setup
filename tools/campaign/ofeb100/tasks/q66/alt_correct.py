RATE = {"outright": 1250, "calendar_spread": 250}
KEYS = ("outright", "calendar_spread")


def _zero(status):
    return {
        "status": status,
        "sent": [],
        "refused": [],
        "final_positions": {"outright": 0, "calendar_spread": 0},
        "gross_cents": 0,
        "limit_cents": 0,
    }


def _valid(packet):
    cap = packet["limits"].get("max_gross_cents")
    if cap is None or cap < 0:
        return False
    if packet["state"] not in ("known", "unknown"):
        return False
    marks = packet["marks"]
    held = packet["positions"]
    for key in KEYS:
        if key not in marks or key not in held or marks[key] <= 0:
            return False
    seen = []
    for row in packet["orders"]:
        if row["seq"] <= 0 or row["seq"] in seen:
            return False
        if row["qty"] == 0 or row["leg"] not in RATE:
            return False
        seen.append(row["seq"])
    return True


def _exposure(book, marks):
    return (abs(book["outright"]) * marks["outright"] * RATE["outright"]
            + abs(book["calendar_spread"]) * marks["calendar_spread"] * RATE["calendar_spread"])


def screen(packet):
    if not _valid(packet):
        return _zero("invalid")
    if packet["state"] == "unknown":
        return _zero("risk_unknown")

    cap = packet["limits"]["max_gross_cents"]
    marks = packet["marks"]
    book = {key: packet["positions"][key] for key in KEYS}
    sent = []
    refused = []

    ranking = sorted(range(len(packet["orders"])), key=lambda i: packet["orders"][i]["seq"])
    for index in ranking:
        row = packet["orders"][index]
        leg = row["leg"]
        delta = row["qty"]
        before = abs(book[leg])
        trial = {key: book[key] for key in KEYS}
        trial[leg] = trial[leg] + delta
        after = abs(trial[leg])
        if after < before or _exposure(trial, marks) <= cap:
            book = trial
            sent.append([row["seq"], leg, delta])
        else:
            refused.append([row["seq"], "exposure_limit"])

    return {
        "status": "ok",
        "sent": sent,
        "refused": refused,
        "final_positions": {key: book[key] for key in KEYS},
        "gross_cents": _exposure(book, marks),
        "limit_cents": cap,
    }
