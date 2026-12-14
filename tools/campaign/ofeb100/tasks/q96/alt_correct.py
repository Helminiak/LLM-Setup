PACKET_NAMES = {"results", "min_items", "min_uncontaminated", "threshold_num", "threshold_den"}


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _rejected(status):
    return {
        "status": status,
        "item_count": 0,
        "effective_count": 0,
        "total_points": 0,
        "capability_points": 0,
        "compliance_points": 0,
        "prompt_exposed_points": 0,
        "margin_num": 0,
        "capability_num": 0,
        "capability_den": 0,
        "compliance_num": 0,
        "compliance_den": 0,
    }


def _well_formed(packet):
    if not isinstance(packet, dict):
        return False
    if len(packet) != len(PACKET_NAMES) or not PACKET_NAMES.issubset(packet):
        return False
    if not _integer(packet["min_items"]) or packet["min_items"] < 1:
        return False
    if not _integer(packet["min_uncontaminated"]) or packet["min_uncontaminated"] < 1:
        return False
    tn = packet["threshold_num"]
    td = packet["threshold_den"]
    if not _integer(tn) or tn < 0:
        return False
    if not _integer(td) or td < 1 or tn > td:
        return False
    rows = packet["results"]
    if not isinstance(rows, list) or len(rows) == 0:
        return False
    ids = set()
    for row in rows:
        if not isinstance(row, list) or len(row) != 4:
            return False
        item_id, correct, exposed, points = row
        if not _integer(item_id) or item_id < 0 or item_id in ids:
            return False
        ids.add(item_id)
        if not _integer(correct) or correct not in (0, 1):
            return False
        if not _integer(exposed) or exposed not in (0, 1):
            return False
        if not _integer(points) or points < 1:
            return False
    return True


def _gcd_fraction(numerator, denominator):
    if numerator == 0:
        return 0, 1
    x, y = abs(numerator), denominator
    while y:
        x, y = y, x % y
    return numerator // x, denominator // x


def derive(packet):
    if not _well_formed(packet):
        return _rejected("invalid")
    rows = packet["results"]
    exposed_points = sum(r[3] for r in rows if r[2] == 1)
    correct_points = sum(r[3] for r in rows if r[1] == 1)
    leaked_correct = sum(r[3] for r in rows if r[1] == 1 and r[2] == 1)
    clean_correct = correct_points - leaked_correct
    clean_rows = sum(1 for r in rows if r[2] == 0)
    if len(rows) < packet["min_items"] or clean_rows < packet["min_uncontaminated"]:
        return _rejected("insufficient")
    total = sum(r[3] for r in rows)
    cap_n, cap_d = _gcd_fraction(clean_correct, total)
    if exposed_points == 0:
        comp_n, comp_d = 0, 0
    else:
        comp_n, comp_d = _gcd_fraction(leaked_correct, exposed_points)
    margin = clean_correct * packet["threshold_den"] - packet["threshold_num"] * total
    if clean_correct == 0 and leaked_correct > 0:
        status = "prompt_compliance_only"
    elif margin > 0:
        status = "capability_above_threshold"
    elif margin == 0:
        status = "capability_at_threshold"
    else:
        status = "capability_below_threshold"
    return {
        "status": status,
        "item_count": len(rows),
        "effective_count": clean_rows,
        "total_points": total,
        "capability_points": clean_correct,
        "compliance_points": leaked_correct,
        "prompt_exposed_points": exposed_points,
        "margin_num": margin,
        "capability_num": cap_n,
        "capability_den": cap_d,
        "compliance_num": comp_n,
        "compliance_den": comp_d,
    }
