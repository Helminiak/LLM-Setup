# violates: double_count_rejection
def attribute(packet):
    def early(code):
        return {"status": code, "commission_ticks": 0, "slippage_ticks": 0,
                "residual_ticks": 0, "commission_cents": 0, "slippage_cents": 0,
                "total_cents": 0, "attributed": []}

    closed_t = packet["closed_t"]
    components = packet["components"]

    if closed_t < 0:
        return early("invalid")
    ids = set()
    for comp in components:
        if comp[1] < 0 or comp[0] <= 0 or comp[0] in ids:
            return early("invalid")
        ids.add(comp[0])

    leg = packet["leg"]
    if leg == "outright":
        tick_cents = 1250
    elif leg == "calendar_spread":
        tick_cents = 250
    else:
        return early("unknown_leg")

    for comp in components:
        classes = set(comp[3])
        if "commission" in classes and "slippage" in classes:
            return early("overlap")
    for comp in components:
        for bucket in comp[3]:
            if bucket != "commission" and bucket != "slippage":
                return early("unknown_bucket")
    for comp in components:
        if not comp[3]:
            return early("unclassified")
    for comp in components:
        if comp[1] > closed_t:
            return early("late_component")

    total_ticks = packet["total_ticks"]
    amount_sum = 0
    for comp in components:
        amount_sum += comp[2]
    if amount_sum != total_ticks:
        return early("imbalance")

    attributed = []
    commission_ticks = 0
    slippage_ticks = 0
    for comp in components:
        if "commission" in comp[3]:
            bucket = "commission"
            for tag in comp[3]:
                if tag == "commission":
                    commission_ticks += comp[2]
        else:
            bucket = "slippage"
            for tag in comp[3]:
                if tag == "slippage":
                    slippage_ticks += comp[2]
        attributed.append([comp[0], bucket])
    attributed.sort(key=lambda row: row[0])
    residual = total_ticks - commission_ticks - slippage_ticks
    return {"status": "ok",
            "commission_ticks": commission_ticks,
            "slippage_ticks": slippage_ticks,
            "residual_ticks": residual,
            "commission_cents": commission_ticks * tick_cents,
            "slippage_cents": slippage_ticks * tick_cents,
            "total_cents": total_ticks * tick_cents,
            "attributed": attributed}
