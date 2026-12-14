# violates: no_duplicate_execution

"""Oracle for the passive execution markout contract."""

HORIZON_NS = 5_000_000_000
MAX_QUOTE_AGE_NS = 1_000_000_000
HALF_TICK_CENTS = {"outright": 625, "calendar": 125}
MONEY_FIELDS = ("capture_cents", "drift_cents", "gross_cents", "net_cents")


def midpoint_at(quotes, fill, anchor, cutoff):
    latest = max(
        (quote for quote in quotes
         if quote["session_id"] == fill["session_id"]
         and quote["book"] == fill["book"]
         and quote["recv_time_ns"] <= cutoff
         and quote["event_time_ns"] <= anchor),
        key=lambda quote: (quote["event_time_ns"], quote["recv_time_ns"], quote["quote_id"]),
        default=None,
    )
    if (latest is None or anchor - latest["event_time_ns"] > MAX_QUOTE_AGE_NS
            or latest["bid_ticks"] >= latest["ask_ticks"]):
        return None
    return latest["bid_ticks"] + latest["ask_ticks"]


def assess_markouts(data):
    cutoff = data["decision_time_ns"]
    fills = [(fill["exec_id"], fill) for fill in data["fills"] if fill["recv_time_ns"] <= cutoff]
    rows = []
    marked = []
    for exec_id, fill in sorted(fills, key=lambda pair: pair[0]):
        row = {key: fill[key] for key in ("order_id", "side", "contracts")}
        row["exec_id"] = exec_id
        row["fee_cents"] = fill["contracts"] * fill["fee_cents_per_contract"]
        row.update(dict.fromkeys((*MONEY_FIELDS, "selection")))

        anchor = fill["event_time_ns"]
        horizon = anchor + HORIZON_NS
        if horizon > cutoff:
            row["status"] = "pending_horizon"
        else:
            start = midpoint_at(data["quotes"], fill, anchor, cutoff)
            end = midpoint_at(data["quotes"], fill, horizon, cutoff)
            if start is None:
                row["status"] = "missing_fill_quote"
            elif end is None:
                row["status"] = "missing_horizon_quote"
            else:
                factor = fill["side"] * fill["contracts"] * HALF_TICK_CENTS[fill["book"]]
                capture = factor * (start - 2 * fill["fill_ticks"])
                drift = factor * (end - start)
                gross = capture + drift
                row.update(status="marked", capture_cents=capture, drift_cents=drift,
                           gross_cents=gross, net_cents=gross - row["fee_cents"],
                           selection="adverse" if drift < 0 else "favorable" if drift > 0 else "flat")
                marked.append(row)
        rows.append(row)

    totals = {
        "executed_contracts": sum(row["contracts"] for row in rows),
        "marked_contracts": sum(row["contracts"] for row in marked),
        "fee_cents": sum(row["fee_cents"] for row in rows),
        "marked_fee_cents": sum(row["fee_cents"] for row in marked),
    }
    totals.update({key: sum(row[key] for row in marked) if marked else None for key in MONEY_FIELDS})
    return {"rows": rows, "totals": totals}
