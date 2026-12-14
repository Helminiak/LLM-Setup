def _integer(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _empty(status, reason):
    return {
        "status": status, "reason": reason,
        "total_obs": 0, "pure_obs": 0,
        "adjusted_num": 0, "adjusted_den": 0,
        "unadjusted_num": 0, "unadjusted_den": 0,
        "effect_sign": 0,
    }


def _shape_ok(packet):
    if not isinstance(packet, dict):
        return False
    if not _integer(packet.get("bucket_minutes")) or packet["bucket_minutes"] <= 0:
        return False
    if not _integer(packet.get("proxy_pct")) or not 0 <= packet["proxy_pct"] <= 100:
        return False
    rows = packet.get("observations")
    if not isinstance(rows, list) or len(rows) == 0:
        return False
    for row in rows:
        if not isinstance(row, list) or len(row) != 3:
            return False
        minute, label, outcome = row
        if not _integer(minute) or minute < 0 or minute > 1439:
            return False
        if not _integer(label) or label not in (0, 1):
            return False
        if not _integer(outcome):
            return False
    return True


def assess(packet):
    if not _shape_ok(packet):
        return _empty("invalid", "invalid")

    width = packet["bucket_minutes"]
    threshold = packet["proxy_pct"]
    rows = packet["observations"]

    # bucket -> [count0, sum0, count1, sum1]
    table = {}
    for row in rows:
        minute, label, outcome = row
        key = minute // width
        cell = table.get(key)
        if cell is None:
            cell = [0, 0, 0, 0]
            table[key] = cell
        pos = 0 if label == 0 else 2
        cell[pos] += 1
        cell[pos + 1] += outcome

    total = len(rows)
    pure = 0
    both_buckets = []
    for cell in table.values():
        c0, s0, c1, s1 = cell
        if c0 == 0 or c1 == 0:
            pure += c0 + c1
        else:
            both_buckets.append((c0, s0, c1, s1))

    if pure * 100 >= threshold * total:
        return {
            "status": "proxy", "reason": "proxy",
            "total_obs": total, "pure_obs": pure,
            "adjusted_num": 0, "adjusted_den": 0,
            "unadjusted_num": 0, "unadjusted_den": 0,
            "effect_sign": 0,
        }

    count0 = sum(c[0] for c in table.values())
    sum0 = sum(c[1] for c in table.values())
    count1 = sum(c[2] for c in table.values())
    sum1 = sum(c[3] for c in table.values())
    raw_num = sum1 * count0 - sum0 * count1
    raw_den = count1 * count0

    strat_num = 0
    strat_den = 0
    for c0, s0, c1, s1 in both_buckets:
        strat_num += s1 * c0 - s0 * c1
        strat_den += c0 * c1

    if strat_num > 0:
        sign = 1
    elif strat_num < 0:
        sign = -1
    else:
        sign = 0

    if strat_num == 0:
        status, reason = "vanishes", "zero_adjusted_effect"
    elif raw_num == 0:
        status, reason = "vanishes", "unadjusted_zero"
    elif (strat_num > 0 and raw_num < 0) or (strat_num < 0 and raw_num > 0):
        status, reason = "vanishes", "sign_flip_under_control"
    else:
        status, reason = "survives", "same_sign_under_control"

    return {
        "status": status, "reason": reason,
        "total_obs": total, "pure_obs": pure,
        "adjusted_num": strat_num, "adjusted_den": strat_den,
        "unadjusted_num": raw_num, "unadjusted_den": raw_den,
        "effect_sign": sign,
    }
