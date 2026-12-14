# violates: deterministic_replay
_KEYS = ("adjustment_cents", "fee_cents", "prices_cents", "reference_cents", "volumes")


def _is_int(x):
    return type(x) is int


def _empty(status, reason):
    return {
        "status": status,
        "reason": reason,
        "used_dependencies": [],
        "missing_dependencies": [],
        "unused_dependencies": [],
        "stat_num": 0,
        "stat_den": 0,
        "stat_sign": 0,
    }


def _valid(packet):
    if type(packet) is not dict:
        return False
    if "inputs" not in packet or type(packet["inputs"]) is not dict:
        return False
    inputs = packet["inputs"]
    if set(inputs) != set(_KEYS):
        return False
    prices = inputs["prices_cents"]
    volumes = inputs["volumes"]
    if type(prices) is not list or not prices:
        return False
    for p in prices:
        if not _is_int(p) or p < 0:
            return False
    if type(volumes) is not list or not volumes or len(volumes) != len(prices):
        return False
    for v in volumes:
        if not _is_int(v) or v <= 0:
            return False
    if not _is_int(inputs["reference_cents"]):
        return False
    if not _is_int(inputs["fee_cents"]) or inputs["fee_cents"] < 0:
        return False
    if not _is_int(inputs["adjustment_cents"]):
        return False
    for flag in ("include_fee", "include_adjustment"):
        if flag not in packet or not _is_int(packet[flag]) or packet[flag] not in (0, 1):
            return False
    declared = packet.get("declared_dependencies")
    if type(declared) is not list:
        return False
    seen = set()
    for name in declared:
        if type(name) is not str or name not in _KEYS or name in seen:
            return False
        seen.add(name)
    return True


def derive(packet):
    if not _valid(packet):
        return _empty("invalid", "invalid")
    inputs = packet["inputs"]
    prices = inputs["prices_cents"]
    volumes = inputs["volumes"]
    reference = inputs["reference_cents"]
    fee = inputs["fee_cents"]
    adjustment = inputs["adjustment_cents"]
    use_fee = packet["include_fee"]
    use_adjustment = packet["include_adjustment"]

    weighted_sum = 0
    total_volume = 0
    for p, v in zip(prices, volumes):
        weighted_sum += p * v
        total_volume += v

    stat_num = weighted_sum - reference * total_volume
    if use_adjustment == 1:
        stat_num += adjustment * total_volume
    if use_fee == 1:
        stat_num -= fee * total_volume
    stat_den = total_volume

    if stat_num > 0:
        stat_sign = 1
    elif stat_num < 0:
        stat_sign = -1
    else:
        stat_sign = 0

    used = ["prices_cents", "reference_cents", "volumes"]
    if use_adjustment == 1:
        used.append("adjustment_cents")
    if use_fee == 1:
        used.append("fee_cents")
    used_set = set(used)
    declared_set = set(packet["declared_dependencies"])
    missing = sorted(used_set - declared_set)
    unused = sorted(declared_set - used_set)

    if missing:
        status, reason = "incomplete", "missing_dependency"
    elif unused:
        status, reason = "unused_declaration", "unused_dependency"
    else:
        status, reason = "ok", "ok"

    return {
        "status": status,
        "reason": reason,
        "used_dependencies": sorted(used_set),
        "missing_dependencies": missing,
        "unused_dependencies": unused,
        "stat_num": stat_num,
        "stat_den": stat_den,
        "stat_sign": stat_sign,
    }

_CALLS = 0
_REFERENCE_DERIVE = derive


def derive(packet):
    global _CALLS
    result = _REFERENCE_DERIVE(packet)
    _CALLS += 1
    if _CALLS % 2 == 0:
        result["stat_num"] += 1
    return result
