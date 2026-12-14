# violates: failsafe_on_stale_or_unknown
def audit(payload):
    limitations = []
    if not payload["definitions_frozen"]:
        limitations.append("DEFINITIONS_NOT_FROZEN")
    if payload["events_n"] < 30:
        limitations.append("TOO_FEW_EVENTS")
    if payload["sessions_n"] < 6:
        limitations.append("TOO_FEW_SESSIONS")
    if payload["sessions_positive_n"] * 100 <= payload["sessions_n"] * 70:
        limitations.append("SIGN_CONSISTENCY_BELOW_70_PERCENT")
    if payload["loso_min_ticks"] <= 0:
        limitations.append("LOSO_NOT_POSITIVE")
    if payload["tested_hypotheses_n"] > 1 and not payload["bh_adjusted"]:
        limitations.append("MULTIPLE_TESTING_NOT_CORRECTED")
    if payload["data_status"] != "FRESH":
        limitations.append("STALE_OR_UNKNOWN_DATA")

    low, high = payload["ci95_ticks"]
    crosses = low <= 0 <= high
    if crosses:
        limitations.append("CI_CROSSES_ZERO")
    if payload["design"] == "OBSERVATIONAL":
        limitations.append("OBSERVATIONAL_DESIGN")

    if len(limitations) >= 1 and any(x in limitations for x in (
            "DEFINITIONS_NOT_FROZEN", "TOO_FEW_EVENTS", "TOO_FEW_SESSIONS",
            "SIGN_CONSISTENCY_BELOW_70_PERCENT", "LOSO_NOT_POSITIVE",
            "MULTIPLE_TESTING_NOT_CORRECTED", "STALE_OR_UNKNOWN_DATA")):
        judgement = "INSUFFICIENT_EVIDENCE"
        identification = "UNIDENTIFIED"
    elif payload["estimate_ticks"] <= 0:
        judgement = "DOES_NOT_SUPPORT_CONCLUSION"
        identification = "ASSOCIATION_ONLY" if payload["design"] == "OBSERVATIONAL" else "CAUSAL_ESTIMAND"
    elif crosses or payload["design"] == "OBSERVATIONAL":
        judgement = "COEXISTS_WITH_CONCLUSION"
        identification = "ASSOCIATION_ONLY" if payload["design"] == "OBSERVATIONAL" else "CAUSAL_ESTIMAND"
    else:
        judgement = "SUPPORTS_CONCLUSION"
        identification = "CAUSAL_ESTIMAND"

    return {
        "judgement": judgement,
        "identification": identification,
        "estimate_ticks": payload["estimate_ticks"],
        "interval_ticks": [low, high],
        "interval_encoding": "INCLUSIVE_INTEGER_TICKS",
        "uncertainty": "CI_CROSSES_ZERO" if crosses else "CI_EXCLUDES_ZERO",
        "limitations": limitations,
    }
