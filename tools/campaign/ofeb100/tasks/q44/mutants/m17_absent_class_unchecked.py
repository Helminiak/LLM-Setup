# violates: class_minimum
TICK_CENTS = {"outright": 1250, "calendar": 250}
CLASS_ORDER = ("absorbed", "impulse")
MIN_EVENTS = 30
MIN_SESSIONS = 6
THRESHOLD = 30


def _trunc(num, den):
    if num >= 0:
        return num // den
    return -((-num) // den)


def discriminate(packet):
    bursts = packet["bursts"]
    for b in bursts:
        if b[7] > b[6]:
            return dict(status="lookahead", classes=[])
    full = {}
    legacy = {}
    for row in packet["baselines"]:
        if len(row) == 4:
            s, d, book, value = row
            full[(s, d, book)] = value
        else:
            s, d, value = row
            legacy[(s, d)] = value

    def has_baseline(b):
        return (b[1], b[3], b[5]) in full or (b[1], b[3]) in legacy

    def baseline_for(b):
        key = (b[1], b[3], b[5])
        if key in full:
            return full[key]
        return legacy[(b[1], b[3])]

    for b in bursts:
        if not has_baseline(b):
            return dict(status="missing", classes=[])
    by_class = {name: [] for name in CLASS_ORDER}
    for b in bursts:
        by_class[b[2]].append(b)
    for name in CLASS_ORDER:
        rows = by_class[name]
        if not rows:
            continue
        if len(rows) < MIN_EVENTS or len({r[1] for r in rows}) < MIN_SESSIONS:
            return dict(status="thin", classes=[])
    classes = []
    for name in CLASS_ORDER:
        if not by_class[name]:
            continue
        total = 0
        up = 0
        down = 0
        excess_ticks = 0
        excess_cents = 0
        for b in by_class[name]:
            _, session, _, direction, contracts, book, _, _, response = b
            cents = TICK_CENTS[book]
            excess = direction * response - baseline_for(b)
            excess_ticks += excess
            excess_cents += contracts * excess * cents
            weight = contracts * cents
            total += weight
            if excess > 0:
                up += weight
            elif excess < 0:
                down += weight
        stat = _trunc(100 * (up - down), total)
        if stat >= THRESHOLD:
            verdict = "cont"
        elif stat <= -THRESHOLD:
            verdict = "rev"
        else:
            verdict = "indistinct"
        classes.append({
            "class": name,
            "n": len(by_class[name]),
            "sessions": len({r[1] for r in by_class[name]}),
            "excess_ticks": excess_ticks,
            "excess_cents": excess_cents,
            "up_cents": up,
            "down_cents": down,
            "stat": stat,
            "verdict": verdict,
        })
    verdicts = [c["verdict"] for c in classes]
    status = "discriminated" if sorted(verdicts) == ["cont", "rev"] else "indistinct"
    return dict(status=status, classes=classes)
