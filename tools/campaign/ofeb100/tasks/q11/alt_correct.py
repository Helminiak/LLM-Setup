import random


def baseline(data):
    answer = {"sessions": [], "mean": [], "loso_min": [], "ci95": []}
    values = []
    t = data["decision_time_ns"]
    for day in range(max(1, data["session"] - 20), data["session"]):
        candidates = ((r["revision"], r["volume"]) for r in data["rows"]
                      if r["session"] == day and r["direction"] == data["direction"]
                      and r["minute"] == data["minute"]
                      and r["recv_time_ns"] <= t and r["event_time_ns"] <= t)
        _, size = max(candidates, default=(-1, -1))
        if size != -1:
            answer["sessions"].append(day)
            values.append(size)

    count = len(values)
    if count >= 5:
        answer["mean"] = [sum(values), count]
        deleted = [sum(values[:i] + values[i+1:]) for i in range(count)]
        answer["loso_min"] = [min(deleted), count - 1]
        picker = random.Random(5)
        draws = []
        for trial in range(2000):
            subtotal = 0
            for index in range(count):
                subtotal += picker.choice(values)
            draws.append(subtotal)
        draws.sort()
        answer["ci95"] = [draws[50], draws[-51]]
    return answer
