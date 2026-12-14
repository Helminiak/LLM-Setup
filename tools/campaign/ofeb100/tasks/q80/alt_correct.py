TICK_CENTS = {"outright": 1250, "calendar_spread": 250}
VALIDATIONS = ("walk_forward", "in_sample", "reused")
GATE_ORDER = ("insufficient_sample", "look_ahead_evidence", "not_out_of_sample",
              "not_cost_positive", "not_significant_after_multiplicity")


def _blank(code):
    return {"status": code, "blockers": [], "tick_cents": 0, "net_edge_ticks": 0,
            "net_edge_cents_per_trade": 0, "position_edge_cents": 0,
            "min_gross_ticks_for_positive_net": 0}


def _nonconforming(p):
    checks = (
        p["contracts"] > 0,
        0 <= p["as_of"],
        0 <= p["evidence_cutoff"],
        0 <= p["round_trip_cost_ticks"],
        0 <= p["effective_n"] <= p["n_trades"],
        0 <= p["sessions"],
        1 <= p["n_variants_tested"],
        0 <= p["p_value_ppm"] <= 1000000,
        1 <= p["alpha_ppm"] <= 1000000,
        p["validation"] in VALIDATIONS,
    )
    return not all(checks)


def assess(packet):
    if _nonconforming(packet):
        return _blank("invalid")
    rate = TICK_CENTS.get(packet["leg"])
    if rate is None:
        return _blank("unknown_leg")

    edge = packet["gross_ticks_per_trade"] - packet["round_trip_cost_ticks"]
    failed = {
        "insufficient_sample": (packet["n_trades"] < 30 or packet["effective_n"] < 20
                                or packet["sessions"] < 6),
        "look_ahead_evidence": packet["evidence_cutoff"] > packet["as_of"],
        "not_out_of_sample": packet["validation"] != "walk_forward",
        "not_cost_positive": edge <= 0,
        "not_significant_after_multiplicity":
            packet["p_value_ppm"] * packet["n_variants_tested"] > packet["alpha_ppm"],
    }
    blockers = [code for code in GATE_ORDER if failed[code]]
    cents = edge * rate
    return {"status": "actionable" if not blockers else "not_actionable",
            "blockers": blockers,
            "tick_cents": rate,
            "net_edge_ticks": edge,
            "net_edge_cents_per_trade": cents,
            "position_edge_cents": cents * packet["contracts"],
            "min_gross_ticks_for_positive_net": packet["round_trip_cost_ticks"] + 1}
