RATES = {"outright": 1250, "calendar_spread": 250}


def _zero(status):
    return {
        "status": status,
        "commission_ticks": 0,
        "slippage_ticks": 0,
        "residual_ticks": 0,
        "commission_cents": 0,
        "slippage_cents": 0,
        "total_cents": 0,
        "attributed": [],
    }


def _geometry_bad(closed_t, components):
    if closed_t < 0:
        return True
    seen = set()
    for cid, t, amount, buckets in components:
        if t < 0 or cid <= 0 or cid in seen:
            return True
        seen.add(cid)
    return False


def attribute(packet):
    closed_t = packet["closed_t"]
    components = packet["components"]
    if _geometry_bad(closed_t, components):
        return _zero("invalid")

    rate = RATES.get(packet["leg"])
    if rate is None:
        return _zero("unknown_leg")

    bucket_sets = [set(row[3]) for row in components]
    if any({"commission", "slippage"} <= bs for bs in bucket_sets):
        return _zero("overlap")
    if any(not (bs <= {"commission", "slippage"}) for bs in bucket_sets):
        return _zero("unknown_bucket")
    if any(len(bs) == 0 for bs in bucket_sets):
        return _zero("unclassified")
    if any(comp[1] > closed_t for comp in components):
        return _zero("late_component")

    total = packet["total_ticks"]
    if sum(row[2] for row in components) != total:
        return _zero("imbalance")

    slip = sum(row[2] for row, bs in zip(components, bucket_sets) if "commission" not in bs)
    comm = sum(row[2] for row, bs in zip(components, bucket_sets) if "commission" in bs)
    listing = sorted(
        [[row[0], "commission" if "commission" in bs else "slippage"]
         for row, bs in zip(components, bucket_sets)],
        key=lambda pair: pair[0],
    )
    return {
        "status": "ok",
        "commission_ticks": comm,
        "slippage_ticks": slip,
        "residual_ticks": total - comm - slip,
        "commission_cents": comm * rate,
        "slippage_cents": slip * rate,
        "total_cents": total * rate,
        "attributed": listing,
    }
