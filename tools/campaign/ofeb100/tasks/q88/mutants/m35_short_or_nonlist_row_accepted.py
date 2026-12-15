# violates: invalid_rejection
def _is_int(v):
    return type(v) is int


def _zero(status, reason):
    return {
        "status": status,
        "reason": reason,
        "total_obs": 0,
        "pure_obs": 0,
        "adjusted_num": 0,
        "adjusted_den": 0,
        "unadjusted_num": 0,
        "unadjusted_den": 0,
        "effect_sign": 0,
    }


def _valid(packet):
    if type(packet) is not dict:
        return False
    bm = packet.get("bucket_minutes")
    if not _is_int(bm) or bm <= 0:
        return False
    pp = packet.get("proxy_pct")
    if not _is_int(pp) or pp < 0 or pp > 100:
        return False
    obs = packet.get("observations")
    if type(obs) is not list or not obs:
        return False
    for row in obs:
        if type(row) is dict:
            row = [row.get("t"), row.get("v"), row.get("y")]
        elif type(row) is list:
            if len(row) > 3:
                return False
            if len(row) < 3:
                row = row + [0] * (3 - len(row))
        else:
            return False
        t, v, y = row
        if not _is_int(t) or t < 0 or t > 1439:
            return False
        if not _is_int(v) or v not in (0, 1):
            return False
        if not _is_int(y):
            return False
    return True


def assess(packet):
    if not _valid(packet):
        return _zero("invalid", "invalid")

    bucket_minutes = packet["bucket_minutes"]
    proxy_pct = packet["proxy_pct"]
    observations = packet["observations"]
    total_obs = len(observations)

    buckets = {}
    for row in observations:
        if type(row) is dict:
            row = [row.get("t"), row.get("v"), row.get("y")]
        elif len(row) < 3:
            row = row + [0] * (3 - len(row))
        t, v, y = row
        b = t // bucket_minutes
        rec = buckets.get(b)
        if rec is None:
            rec = [0, 0, 0, 0]
            buckets[b] = rec
        if v == 0:
            rec[0] += 1
            rec[2] += y
        else:
            rec[1] += 1
            rec[3] += y

    pure_obs = 0
    for n0, n1, s0, s1 in buckets.values():
        if n0 == 0 or n1 == 0:
            pure_obs += n0 + n1

    if 100 * pure_obs >= proxy_pct * total_obs:
        out = _zero("proxy", "proxy")
        out["total_obs"] = total_obs
        out["pure_obs"] = pure_obs
        return out

    n0 = sum(rec[0] for rec in buckets.values())
    n1 = sum(rec[1] for rec in buckets.values())
    s0 = sum(rec[2] for rec in buckets.values())
    s1 = sum(rec[3] for rec in buckets.values())
    unadjusted_num = s1 * n0 - s0 * n1
    unadjusted_den = n1 * n0

    adjusted_num = sum(rec[3] * rec[0] - rec[2] * rec[1] for rec in buckets.values())
    adjusted_den = sum(rec[0] * rec[1] for rec in buckets.values())

    if adjusted_num > 0:
        effect_sign = 1
    elif adjusted_num < 0:
        effect_sign = -1
    else:
        effect_sign = 0

    if adjusted_num == 0:
        status, reason = "vanishes", "zero_adjusted_effect"
    elif unadjusted_num == 0:
        status, reason = "vanishes", "unadjusted_zero"
    elif (adjusted_num > 0) != (unadjusted_num > 0):
        status, reason = "vanishes", "sign_flip_under_control"
    else:
        status, reason = "survives", "same_sign_under_control"

    return {
        "status": status,
        "reason": reason,
        "total_obs": total_obs,
        "pure_obs": pure_obs,
        "adjusted_num": adjusted_num,
        "adjusted_den": adjusted_den,
        "unadjusted_num": unadjusted_num,
        "unadjusted_den": unadjusted_den,
        "effect_sign": effect_sign,
    }
