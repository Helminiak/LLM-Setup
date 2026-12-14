def reconstruct(record):
    # Index each distinct journal entry by the first receipt of any copy.
    index = {}
    for row in record["events"]:
        bucket = index.setdefault((row["session"], row["seq"]), {})
        key = tuple(row[k] for k in ("trade", "qty", "ticks", "event_time_ns"))
        when = row["recv_time_ns"]
        bucket[key] = min(when, bucket.get(key, when))

    audits = []
    for d in record["decisions"]:
        result = dict(status="empty", slot=0, active=[], profile=[], vpoc=[])
        audits.append(result)
        history = []
        for i in range(1, d["through"] + 1):
            bucket = index.get((d["session"], i), {})
            rows = [v for v, time in bucket.items() if time <= d["decision_time_ns"]]
            if len(rows) != 1:
                result.update(slot=i, status="missing" if not rows else "conflict")
                break
            history.append((i, *rows[0]))
        else:
            seen = set()
            volumes = {}
            for i, trade, qty, tick, _ in reversed(history):
                if trade in seen:
                    continue
                seen.add(trade)
                if qty > 0:
                    result["active"].append([trade, i])
                    volumes[tick] = qty + volumes.get(tick, 0)
            result["active"].sort()
            result["profile"] = sorted(map(list, volumes.items()))
            if volumes:
                level = min(volumes, key=lambda t: (-volumes[t], t))
                result["vpoc"].append(level)
                result["status"] = "contradicted" if d["claim"] != level else "supported"
    return {"audits": audits}
