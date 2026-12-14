# violates: validation_precedence
def assess(packet):
    def early(code):
        return {"status": code, "assessments": [], "survivors": [], "pairs": [],
                "excluded_count": 0, "admissible_features": 0, "tested_predictions": 0,
                "move_cents": 0, "position_pnl_cents": 0}

    as_of = packet["as_of"]
    contracts = packet["contracts"]
    observations = packet["observations"]
    explanations = packet["explanations"]

    leg_early = packet["leg"]
    if leg_early not in ("outright", "calendar_spread"):
        return early("unknown_leg")
    if contracts <= 0 or as_of < 0:
        return early("invalid")

    seen_features = set()
    obs_rows = []
    for feature_id, observed_value, observed_at in observations:
        if feature_id <= 0 or observed_at < 0 or feature_id in seen_features:
            return early("invalid")
        seen_features.add(feature_id)
        obs_rows.append((feature_id, observed_value, observed_at))

    if not explanations:
        return early("invalid")
    seen_explanations = set()
    exp_rows = []
    for explanation_id, predictions in explanations:
        if explanation_id <= 0 or explanation_id in seen_explanations:
            return early("invalid")
        seen_explanations.add(explanation_id)
        seen_pred = set()
        pred_rows = []
        for feature_id, predicted_value in predictions:
            if feature_id <= 0 or feature_id in seen_pred:
                return early("invalid")
            seen_pred.add(feature_id)
            pred_rows.append((feature_id, predicted_value))
        exp_rows.append((explanation_id, pred_rows))

    leg = packet["leg"]
    if leg == "outright":
        tick_cents = 1250
    elif leg == "calendar_spread":
        tick_cents = 250
    else:
        return early("unknown_leg")

    admissible = {}
    for feature_id, observed_value, observed_at in obs_rows:
        if observed_at <= as_of:
            admissible[feature_id] = observed_value

    assessments = []
    survivors = []
    survivor_matched = {}
    tested_predictions = 0
    excluded_count = 0
    for explanation_id, pred_rows in exp_rows:
        tested = 0
        matched = 0
        mismatches = []
        for feature_id, predicted_value in pred_rows:
            if feature_id in admissible:
                tested += 1
                observed_value = admissible[feature_id]
                if predicted_value == observed_value:
                    matched += 1
                else:
                    mismatches.append((feature_id, predicted_value, observed_value))
        tested_predictions += tested
        if mismatches:
            excluded_count += 1
            w = min(mismatches, key=lambda row: row[0])
            assessments.append([explanation_id, "excluded", w[0], w[1], w[2]])
        else:
            survivors.append(explanation_id)
            survivor_matched[explanation_id] = matched
            assessments.append([explanation_id, "consistent", 0, 0, 0])

    assessments.sort(key=lambda row: row[0])
    survivors.sort()
    pairs = []
    for i in range(len(survivors)):
        for j in range(i + 1, len(survivors)):
            pairs.append([survivors[i], survivors[j]])

    if not survivors:
        status = "all_excluded"
    elif len(survivors) >= 2:
        status = "indistinguishable"
    elif survivor_matched[survivors[0]] >= 1:
        status = "identified"
    else:
        status = "unconfirmed"

    move_cents = packet["move_ticks"] * tick_cents
    return {"status": status,
            "assessments": assessments,
            "survivors": survivors,
            "pairs": pairs,
            "excluded_count": excluded_count,
            "admissible_features": len(admissible),
            "tested_predictions": tested_predictions,
            "move_cents": move_cents,
            "position_pnl_cents": move_cents * contracts}
