# violates: failsafe_on_stale_or_unknown
def audit(payload):
    low, high = payload["ci95_ticks"]
    failed = (payload["events_n"] < 30 or payload["sessions_n"] < 6 or
              payload["loso_min_ticks"] <= 0)
    return {"judgement": "INSUFFICIENT_EVIDENCE" if failed else "SUPPORTS_CONCLUSION",
            "identification": "UNIDENTIFIED" if failed else "CAUSAL_ESTIMAND",
            "estimate_ticks": payload["estimate_ticks"], "interval_ticks": [low, high],
            "interval_encoding": "INCLUSIVE_INTEGER_TICKS",
            "uncertainty": "CI_CROSSES_ZERO" if low <= 0 <= high else "CI_EXCLUDES_ZERO",
            "limitations": []}
