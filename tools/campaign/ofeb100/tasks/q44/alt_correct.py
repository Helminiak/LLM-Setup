def _signed_floor_free(numer, denom):
    sign = 1 if numer >= 0 else -1
    return sign * (abs(numer) // denom)


def discriminate(packet):
    tick = {"outright": 1250, "calendar": 250}
    rows = packet["bursts"]
    baselines = {(row[0], row[1], row[2]): row[3] for row in packet["baselines"]}

    for row in rows:
        if row[7] - row[6] > 0:
            return {"classes": [], "status": "lookahead"}
    for row in rows:
        if not any(key == (row[1], row[3], row[5]) for key in baselines):
            return {"classes": [], "status": "missing"}

    buckets = {"absorbed": [], "impulse": []}
    for row in rows:
        buckets[row[2]].append(row)
    for name in ("absorbed", "impulse"):
        days = len(set(r[1] for r in buckets[name]))
        if len(buckets[name]) < 30 or days < 6:
            return {"classes": [], "status": "thin"}

    cells = []
    for name in ("absorbed", "impulse"):
        members = buckets[name]
        pos = sum(r[4] * tick[r[5]] for r in members
                  if r[3] * r[8] - baselines[r[1], r[3], r[5]] > 0)
        neg = sum(r[4] * tick[r[5]] for r in members
                  if r[3] * r[8] - baselines[r[1], r[3], r[5]] < 0)
        whole = sum(r[4] * tick[r[5]] for r in members)
        score = _signed_floor_free(100 * (pos - neg), whole)
        if score >= 30:
            label = "cont"
        elif score <= -30:
            label = "rev"
        else:
            label = "indistinct"
        cells.append({
            "class": name,
            "n": len(members),
            "sessions": len(set(r[1] for r in members)),
            "excess_ticks": sum(r[3] * r[8] - baselines[r[1], r[3], r[5]] for r in members),
            "excess_cents": sum(r[4] * (r[3] * r[8] - baselines[r[1], r[3], r[5]]) * tick[r[5]]
                                for r in members),
            "up_cents": pos,
            "down_cents": neg,
            "stat": score,
            "verdict": label,
        })
    labels = [c["verdict"] for c in cells]
    state = "discriminated" if sorted(labels) == ["cont", "rev"] else "indistinct"
    return {"classes": cells, "status": state}
