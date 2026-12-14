"""Index snapshots by book, then locate anchors with binary search."""
from bisect import bisect_right
from collections import defaultdict


def assess_markouts(data):
    cutoff = data["decision_time_ns"]
    quotes = defaultdict(list)
    for quote in data["quotes"]:
        if quote["recv_time_ns"] <= cutoff:
            order = tuple(quote[k] for k in ("event_time_ns", "recv_time_ns", "quote_id"))
            quotes[quote["session_id"], quote["book"]].append(
                (order, quote["bid_ticks"], quote["ask_ticks"])
            )
    for tape in quotes.values():
        tape.sort()
    times = {book: [entry[0][0] for entry in tape] for book, tape in quotes.items()}

    seen = set()
    rows = []
    keys = ("capture_cents", "drift_cents", "gross_cents", "net_cents")
    totals = dict.fromkeys(keys)
    totals.update(executed_contracts=0, marked_contracts=0, fee_cents=0, marked_fee_cents=0)
    for report in sorted(data["fills"], key=lambda fill: (fill["exec_id"], fill["recv_time_ns"])):
        identifier = report["exec_id"]
        if identifier in seen or report["recv_time_ns"] > cutoff:
            continue
        seen.add(identifier)
        fill_time = report["event_time_ns"]
        end_time = fill_time + 5 * 10**9
        book = report["session_id"], report["book"]
        qty = report["contracts"]
        side = report["side"]
        fee = qty * report["fee_cents_per_contract"]
        totals["executed_contracts"] += qty
        totals["fee_cents"] += fee
        row = dict.fromkeys((*keys, "selection"))
        row.update(exec_id=identifier, order_id=report["order_id"], side=side, contracts=qty,
                   fee_cents=fee, status="pending_horizon")
        rows.append(row)
        if end_time > cutoff:
            continue

        mids = []
        for when, missing in ((fill_time, "missing_fill_quote"), (end_time, "missing_horizon_quote")):
            index = bisect_right(times.get(book, ()), when) - 1
            row["status"] = missing
            if index < 0:
                break
            order, bid, ask = quotes[book][index]
            if when - order[0] > 10**9 or bid >= ask:
                break
            mids.append(bid + ask)
        if len(mids) != 2:
            continue

        unit = 125 if report["book"] == "calendar" else 625
        entry = report["fill_ticks"] * 2
        at_fill, later = [(mid - entry) * side * unit * qty for mid in mids]
        drift = later - at_fill
        row.update(zip(keys, (at_fill, drift, later, later - fee)))
        row["status"] = "marked"
        row["selection"] = ("adverse", "flat", "favorable")[(drift > 0) - (drift < 0) + 1]
        totals["marked_contracts"] += qty
        totals["marked_fee_cents"] += fee
        for key in keys:
            totals[key] = (totals[key] or 0) + row[key]
    return {"rows": rows, "totals": totals}
