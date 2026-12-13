# violates: latest_revision
def profile(data):
    latest = {}
    for row in data["trades"]:
        if row["session"] != data["session"] or row["recv_time_ns"] > data["decision_time_ns"]:
            continue
        key = row["id"]
        if key not in latest or row["recv_time_ns"] > latest[key]["recv_time_ns"]:
            latest[key] = row

    volume = {}
    for row in latest.values():
        p, size = row["tick"], row["qty"]
        if size:
            volume[p] = volume.get(p, 0) + size

    ticks = sorted(volume)
    total = sum(volume.values())
    result = dict(levels=[[p, volume[p]] for p in ticks], total=total,
                  vpoc=None, val=None, vah=None, hvn=[], lvn=[])
    if not ticks:
        return result

    center = max(ticks, key=volume.get)
    lo = hi = center
    enclosed = volume[center]
    while 10 * enclosed < 7 * total:
        above = volume.get(hi + 1, 0)
        below = volume.get(lo - 1, 0)
        if hi < ticks[-1] and (lo == ticks[0] or above >= below):
            hi += 1
            enclosed += above
        else:
            lo -= 1
            enclosed += below

    highs, lows = [], []
    for p, size in volume.items():
        left, right = volume.get(p - 1, 0), volume.get(p + 1, 0)
        scaled = 10 * len(ticks) * size
        if size >= max(left, right) and scaled >= 13 * total:
            highs.append((size, p))
        if size < min(left, right) and scaled <= 7 * total:
            lows.append((size, p))
    result.update(vpoc=center, val=lo, vah=hi,
                  hvn=[p for _, p in sorted(highs, reverse=True)[:3]],
                  lvn=[p for _, p in sorted(lows)[:3]])
    return result
