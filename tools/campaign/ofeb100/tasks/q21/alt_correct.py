def audit(payload):
    low, high = payload["ci95_ticks"]
    screen = [
        (not payload["definitions_frozen"], "DEFINITIONS_NOT_FROZEN"),
        (payload["events_n"] < 30, "TOO_FEW_EVENTS"),
        (payload["sessions_n"] < 6, "TOO_FEW_SESSIONS"),
        (payload["sessions_positive_n"] * 100 < payload["sessions_n"] * 70,
         "SIGN_CONSISTENCY_BELOW_70_PERCENT"),
        (payload["loso_min_ticks"] <= 0, "LOSO_NOT_POSITIVE"),
        (payload["tested_hypotheses_n"] > 1 and not payload["bh_adjusted"],
         "MULTIPLE_TESTING_NOT_CORRECTED"),
        (payload["data_status"] != "FRESH", "STALE_OR_UNKNOWN_DATA"),
    ]
    failed_screen = [label for failed, label in screen if failed]
    limits = list(failed_screen)
    crosses = low <= 0 <= high
    if crosses:
        limits.append("CI_CROSSES_ZERO")
    observed = payload["design"] == "OBSERVATIONAL"
    if observed:
        limits.append("OBSERVATIONAL_DESIGN")

    if failed_screen:
        verdict, ident = "INSUFFICIENT_EVIDENCE", "UNIDENTIFIED"
    elif payload["estimate_ticks"] <= 0:
        verdict = "DOES_NOT_SUPPORT_CONCLUSION"
        ident = "ASSOCIATION_ONLY" if observed else "CAUSAL_ESTIMAND"
    elif crosses or observed:
        verdict = "COEXISTS_WITH_CONCLUSION"
        ident = "ASSOCIATION_ONLY" if observed else "CAUSAL_ESTIMAND"
    else:
        verdict, ident = "SUPPORTS_CONCLUSION", "CAUSAL_ESTIMAND"
    return {"judgement": verdict, "identification": ident,
            "estimate_ticks": payload["estimate_ticks"],
            "interval_ticks": [low, high],
            "interval_encoding": "INCLUSIVE_INTEGER_TICKS",
            "uncertainty": "CI_CROSSES_ZERO" if crosses else "CI_EXCLUDES_ZERO",
            "limitations": limits}
