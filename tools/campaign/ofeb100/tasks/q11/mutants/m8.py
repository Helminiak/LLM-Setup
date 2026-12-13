# violates: session_snapshot
from random import Random


def baseline(data):
    end = data["session"]
    cutoff = data["decision_time_ns"]
    latest = {}
    for row in data["rows"]:
        s = row["session"]
        if not end - 20 <= s < end:
            continue
        if row["minute"] != data["minute"] or row["direction"] != data["direction"]:
            continue
        if max(row["event_time_ns"], row["recv_time_ns"]) > cutoff:
            continue
        if row["volume"] == -1:
            continue
        if s not in latest or row["revision"] > latest[s]["revision"]:
            latest[s] = row

    sessions = sorted(s for s in latest if latest[s]["volume"] >= 0)
    x = [latest[s]["volume"] for s in sessions]
    n = len(x)
    if n < 5:
        return dict(sessions=sessions, mean=[], loso_min=[], ci95=[])

    total = sum(x)
    rng = Random(5)
    samples = sorted(sum(x[rng.randrange(n)] for _ in range(n)) for _ in range(2000))
    return dict(sessions=sessions, mean=[total, n], loso_min=[total - max(x), n - 1],
                ci95=[samples[50], samples[1949]])
