def _int(value, name, nonneg=False):
    if type(value) is not int:
        raise ValueError("%s must be an integer" % name)
    if nonneg and value < 0:
        raise ValueError("%s must be non-negative" % name)
    return value


def _validate(events, target_side, target_price_tick, decision_time_ns,
              min_aggressive_qty, min_replenishment_qty):
    if type(target_side) is not str or target_side not in ("A", "B"):
        raise ValueError("target_side must be A or B")
    _int(target_price_tick, "target_price_tick")
    _int(decision_time_ns, "decision_time_ns")
    _int(min_aggressive_qty, "min_aggressive_qty", nonneg=True)
    _int(min_replenishment_qty, "min_replenishment_qty", nonneg=True)
    if type(events) is not list:
        raise ValueError("events must be a list")
    common = ("kind", "side", "price_tick", "event_time_ns", "recv_time_ns",
              "decision_time_ns")
    for e in events:
        if type(e) is not dict:
            raise ValueError("each event must be an object")
        for key in common:
            if key not in e:
                raise ValueError("missing field %s" % key)
        if type(e["kind"]) is not str or e["kind"] not in ("book", "trade"):
            raise ValueError("kind must be book or trade")
        if type(e["side"]) is not str or e["side"] not in ("A", "B"):
            raise ValueError("event side must be A or B")
        _int(e["price_tick"], "price_tick")
        _int(e["event_time_ns"], "event_time_ns")
        _int(e["recv_time_ns"], "recv_time_ns")
        _int(e["decision_time_ns"], "decision_time_ns")
        if e["kind"] == "book":
            if "displayed_qty" not in e:
                raise ValueError("missing field displayed_qty")
            _int(e["displayed_qty"], "displayed_qty", nonneg=True)
        else:
            for key in ("qty", "aggressor", "displayed_before", "displayed_after"):
                if key not in e:
                    raise ValueError("missing field %s" % key)
            _int(e["qty"], "qty", nonneg=True)
            _int(e["displayed_before"], "displayed_before", nonneg=True)
            _int(e["displayed_after"], "displayed_after", nonneg=True)
            if type(e["aggressor"]) is not str or e["aggressor"] not in ("buy", "sell", "unknown"):
                raise ValueError("aggressor must be buy, sell, or unknown")


# Unknown-aggressor trade does not contribute its displayed_after to final_displayed_qty.
def assess(events, target_side, target_price_tick, decision_time_ns, min_aggressive_qty, min_replenishment_qty):
    _validate(events, target_side, target_price_tick, decision_time_ns,
              min_aggressive_qty, min_replenishment_qty)
    eligible = [e for e in events
                if e["recv_time_ns"] <= decision_time_ns
                and e["decision_time_ns"] <= decision_time_ns]
    eligible = [e for _, e in sorted(
        enumerate(eligible),
        key=lambda p: (p[1]["event_time_ns"], p[1]["recv_time_ns"], p[0]))]
    aggressive = 0
    replenished = 0
    continuation = 0
    unknown_qty = 0
    unknown_present = False
    final_displayed = None
    wanted = "buy" if target_side == "A" else "sell"
    beyond = target_price_tick + 1 if target_side == "A" else target_price_tick - 1
    for e in eligible:
        if e["kind"] == "book":
            if e["side"] == target_side and e["price_tick"] == target_price_tick:
                final_displayed = e["displayed_qty"]
            continue
        if e["side"] != target_side:
            continue
        price_tick = e["price_tick"]
        aggressor = e["aggressor"]
        qty = e["qty"]
        if price_tick == target_price_tick:
            replenished += max(0, e["displayed_after"] - max(0, e["displayed_before"] - qty))
            if aggressor != "unknown":
                final_displayed = e["displayed_after"]
            if aggressor == "unknown":
                unknown_qty += qty
                unknown_present = True
            elif aggressor == wanted:
                aggressive += qty
        elif price_tick == beyond and aggressor == wanted:
            continuation += qty
    if final_displayed is None:
        final_displayed = 0
    absorption_evidence = (aggressive >= min_aggressive_qty
                           and replenished >= min_replenishment_qty
                           and final_displayed > 0)
    continuation_evidence = continuation > 0
    if absorption_evidence and continuation_evidence:
        label, reason = "abstain", "conflicting_absorption_and_exhaustion_evidence"
    elif unknown_present:
        label, reason = "abstain", "unknown_aggressor_direction"
    elif aggressive < min_aggressive_qty:
        label, reason = "abstain", "insufficient_aggressive_volume"
    elif absorption_evidence:
        label, reason = "absorption", "replenishment_after_aggressive_trades"
    elif (aggressive >= min_aggressive_qty and final_displayed == 0
          and continuation_evidence and replenished < min_replenishment_qty):
        label, reason = "exhaustion", "level_consumed_with_continuation"
    else:
        label, reason = "abstain", "insufficient_evidence"
    return {"label": label, "reason": reason, "aggressive_qty": aggressive,
            "replenished_qty": replenished, "continuation_qty": continuation,
            "unknown_qty": unknown_qty, "final_displayed_qty": final_displayed}
