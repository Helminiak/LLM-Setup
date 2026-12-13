# violates: failsafe_on_stale_or_unknown
def audit(payload):
    low, high = payload["ci95_ticks"]
    limits = []
    if low <= 0 <= high:
        limits.append("CI_CROSSES_ZERO")
    return {"judgement": "SUPPORTS_CONCLUSION" if payload["estimate_ticks"] > 0 else "DOES_NOT_SUPPORT_CONCLUSION",
            "identification": "CAUSAL_ESTIMAND", "estimate_ticks": payload["estimate_ticks"],
            "interval_ticks": [low, high], "interval_encoding": "INCLUSIVE_INTEGER_TICKS",
            "uncertainty": "CI_CROSSES_ZERO" if low <= 0 <= high else "CI_EXCLUDES_ZERO",
            "limitations": limits}
