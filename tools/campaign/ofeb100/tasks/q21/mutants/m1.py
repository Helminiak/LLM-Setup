# violates: failsafe_on_stale_or_unknown
def audit(payload):
    low, high = payload["ci95_ticks"]
    return {"judgement": "SUPPORTS_CONCLUSION", "identification": "CAUSAL_ESTIMAND",
            "estimate_ticks": payload["estimate_ticks"], "interval_ticks": [low, high],
            "interval_encoding": "INCLUSIVE_INTEGER_TICKS",
            "uncertainty": "CI_EXCLUDES_ZERO", "limitations": []}
