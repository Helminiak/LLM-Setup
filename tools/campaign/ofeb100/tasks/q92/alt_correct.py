NAMES = ("prices_cents", "volumes", "reference_cents", "fee_cents", "adjustment_cents")


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _reject():
    return {
        "status": "invalid",
        "reason": "invalid",
        "used_dependencies": [],
        "missing_dependencies": [],
        "unused_dependencies": [],
        "stat_num": 0,
        "stat_den": 0,
        "stat_sign": 0,
    }


def _is_well_formed(packet):
    if not isinstance(packet, dict):
        return False
    data = packet.get("inputs")
    if not isinstance(data, dict) or sorted(data.keys()) != sorted(NAMES):
        return False
    price_list = data["prices_cents"]
    volume_list = data["volumes"]
    if not isinstance(price_list, list) or len(price_list) == 0:
        return False
    if any(not _integer(p) or p < 0 for p in price_list):
        return False
    if not isinstance(volume_list, list) or len(volume_list) != len(price_list):
        return False
    if any(not _integer(v) or v < 1 for v in volume_list):
        return False
    if not _integer(data["reference_cents"]):
        return False
    if not _integer(data["fee_cents"]) or data["fee_cents"] < 0:
        return False
    if not _integer(data["adjustment_cents"]):
        return False
    if packet.get("include_fee") not in (0, 1) or not _integer(packet.get("include_fee")):
        return False
    if (packet.get("include_adjustment") not in (0, 1)
            or not _integer(packet.get("include_adjustment"))):
        return False
    declared = packet.get("declared_dependencies")
    if not isinstance(declared, list):
        return False
    if any(not isinstance(n, str) for n in declared):
        return False
    if len(set(declared)) != len(declared):
        return False
    if any(n not in NAMES for n in declared):
        return False
    return True


def derive(packet):
    if not _is_well_formed(packet):
        return _reject()
    data = packet["inputs"]
    pairs = list(zip(data["prices_cents"], data["volumes"]))
    volume_total = sum(v for _, v in pairs)
    price_base = sum((p - data["reference_cents"]) * v for p, v in pairs)
    adj_flag = packet["include_adjustment"]
    fee_flag = packet["include_fee"]
    stat_num = price_base
    if adj_flag:
        stat_num += data["adjustment_cents"] * volume_total
    if fee_flag:
        stat_num -= data["fee_cents"] * volume_total
    stat_sign = (stat_num > 0) - (stat_num < 0)

    required = {"prices_cents", "volumes", "reference_cents"}
    if adj_flag:
        required.add("adjustment_cents")
    if fee_flag:
        required.add("fee_cents")
    claimed = set(packet["declared_dependencies"])
    missing = list(sorted(required - claimed))
    unused = list(sorted(claimed - required))
    if missing:
        status, reason = "incomplete", "missing_dependency"
    elif unused:
        status, reason = "unused_declaration", "unused_dependency"
    else:
        status, reason = "ok", "ok"
    return {
        "status": status,
        "reason": reason,
        "used_dependencies": sorted(required),
        "missing_dependencies": missing,
        "unused_dependencies": unused,
        "stat_num": stat_num,
        "stat_den": volume_total,
        "stat_sign": stat_sign,
    }
