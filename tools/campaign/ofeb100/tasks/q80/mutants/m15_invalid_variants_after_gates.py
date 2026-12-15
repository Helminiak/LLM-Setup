# violates: validation_precedence
def assess(packet):
    def early(code):
        return {"status": code, "blockers": [], "tick_cents": 0,
                "net_edge_ticks": 0, "net_edge_cents_per_trade": 0,
                "position_edge_cents": 0,
                "min_gross_ticks_for_positive_net": 0}

    contracts = packet["contracts"]
    as_of = packet["as_of"]
    cutoff = packet["evidence_cutoff"]
    gross = packet["gross_ticks_per_trade"]
    cost = packet["round_trip_cost_ticks"]
    n_trades = packet["n_trades"]
    effective_n = packet["effective_n"]
    sessions = packet["sessions"]
    variants = packet["n_variants_tested"]
    p_ppm = packet["p_value_ppm"]
    alpha = packet["alpha_ppm"]
    validation = packet["validation"]

    if contracts <= 0 or as_of < 0 or cutoff < 0 or cost < 0:
        return early("invalid")
    if effective_n < 0 or sessions < 0 or effective_n > n_trades:
        return early("invalid")
    if p_ppm < 0 or p_ppm > 1000000:
        return early("invalid")
    if alpha < 1 or alpha > 1000000:
        return early("invalid")
    if validation not in ("walk_forward", "in_sample", "reused"):
        return early("invalid")

    leg = packet["leg"]
    if leg == "outright":
        tick_cents = 1250
    elif leg == "calendar_spread":
        tick_cents = 250
    else:
        return early("unknown_leg")

    net_ticks = gross - cost
    blockers = []
    if n_trades < 30 or effective_n < 20 or sessions < 6:
        blockers.append("insufficient_sample")
    if cutoff > as_of:
        blockers.append("look_ahead_evidence")
    if validation != "walk_forward":
        blockers.append("not_out_of_sample")
    if net_ticks <= 0:
        blockers.append("not_cost_positive")
    if p_ppm * variants > alpha:
        blockers.append("not_significant_after_multiplicity")

    if blockers:
        net_cents = net_ticks * tick_cents
        return {"status": "not_actionable", "blockers": blockers,
                "tick_cents": tick_cents,
                "net_edge_ticks": net_ticks,
                "net_edge_cents_per_trade": net_cents,
                "position_edge_cents": net_cents * contracts,
                "min_gross_ticks_for_positive_net": cost + 1}
    if variants < 1:
        return early("invalid")

    net_cents = net_ticks * tick_cents
    return {"status": "actionable", "blockers": [],
            "tick_cents": tick_cents,
            "net_edge_ticks": net_ticks,
            "net_edge_cents_per_trade": net_cents,
            "position_edge_cents": net_cents * contracts,
            "min_gross_ticks_for_positive_net": cost + 1}
