# violates: signed_excess, discriminating_statistic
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
    baselines = {}
    for s, d, book, value in packet["baselines"]:
        baselines[(s, d, book)] = value
    for b in bursts:
        if (b[1], b[3], b[5]) not in baselines:
            return dict(status="missing", classes=[])
    by_class = {name: [] for name in CLASS_ORDER}
    seen_impulse = False
    for b in bursts:
        if b[2] == "impulse":
            seen_impulse = True
        by_class["impulse" if seen_impulse else "absorbed"].append(b)
    for name in CLASS_ORDER:
        rows = by_class[name]
        if len(rows) < MIN_EVENTS or len({r[1] for r in rows}) < MIN_SESSIONS:
            return dict(status="thin", classes=[])
    classes = []
    for name in CLASS_ORDER:
        total = 0
        up = 0
        down = 0
        excess_ticks = 0
        excess_cents = 0
        for b in by_class[name]:
            _, session, _, direction, contracts, book, _, _, response = b
            cents = TICK_CENTS[book]
            excess = direction * response - baselines[(session, direction, book)]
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
