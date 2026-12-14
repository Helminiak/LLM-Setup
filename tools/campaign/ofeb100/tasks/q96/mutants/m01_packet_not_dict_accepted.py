# violates: invalid_inputs
_KEYS = ("results", "min_items", "min_uncontaminated", "threshold_num", "threshold_den")


def _is_int(x):
    return type(x) is int


def _zero(status):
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


def _reduce(num, den):
    if num == 0:
        return 0, 1
    a, b = abs(num), den
    while b:
        a, b = b, a % b
    return num // a, den // a


def _valid(packet):
    if type(packet) is not dict:
        return False
    if set(packet) != set(_KEYS):
        return False
    if not _is_int(packet["min_items"]) or packet["min_items"] < 1:
        return False
    if not _is_int(packet["min_uncontaminated"]) or packet["min_uncontaminated"] < 1:
        return False
    if not _is_int(packet["threshold_num"]) or packet["threshold_num"] < 0:
        return False
    if not _is_int(packet["threshold_den"]) or packet["threshold_den"] < 1:
        return False
    if packet["threshold_num"] > packet["threshold_den"]:
        return False
    results = packet["results"]
    if type(results) is not list or not results:
        return False
    seen = set()
    for row in results:
        if type(row) is not list or len(row) != 4:
            return False
        item_id, correct, prompt_gave_answer, points = row
        if not _is_int(item_id) or item_id < 0:
            return False
        if item_id in seen:
            return False
        seen.add(item_id)
        if not _is_int(correct) or correct not in (0, 1):
            return False
        if not _is_int(prompt_gave_answer) or prompt_gave_answer not in (0, 1):
            return False
        if not _is_int(points) or points < 1:
            return False
    return True


def derive(packet):
    if type(packet) is not dict:
        return _zero("insufficient")
    if not _valid(packet):
        return _zero("invalid")

    results = packet["results"]
    min_items = packet["min_items"]
    min_uncontaminated = packet["min_uncontaminated"]
    threshold_num = packet["threshold_num"]
    threshold_den = packet["threshold_den"]

    item_count = len(results)
    effective_count = 0
    total_points = 0
    capability_points = 0
    compliance_points = 0
    prompt_exposed_points = 0

    for item_id, correct, prompt_gave_answer, points in results:
        total_points += points
        if prompt_gave_answer == 0:
            effective_count += 1
            if correct == 1:
                capability_points += points
        else:
            prompt_exposed_points += points
            if correct == 1:
                compliance_points += points

    if item_count < min_items or effective_count < min_uncontaminated:
        return _zero("insufficient")

    capability_num, capability_den = _reduce(capability_points, total_points)
    if prompt_exposed_points == 0:
        compliance_num, compliance_den = 0, 0
    else:
        compliance_num, compliance_den = _reduce(compliance_points, prompt_exposed_points)

    margin_num = capability_points * threshold_den - threshold_num * total_points

    if capability_points == 0 and compliance_points > 0:
        status = "prompt_compliance_only"
    elif margin_num > 0:
        status = "capability_above_threshold"
    elif margin_num == 0:
        status = "capability_at_threshold"
    else:
        status = "capability_below_threshold"

    return {
        "status": status,
        "item_count": item_count,
        "effective_count": effective_count,
        "total_points": total_points,
        "capability_points": capability_points,
        "compliance_points": compliance_points,
        "prompt_exposed_points": prompt_exposed_points,
        "margin_num": margin_num,
        "capability_num": capability_num,
        "capability_den": capability_den,
        "compliance_num": compliance_num,
        "compliance_den": compliance_den,
    }


_orig_derive = derive


def derive(packet):
    try:
        return _orig_derive(packet)
    except Exception:
        return _zero("insufficient")
