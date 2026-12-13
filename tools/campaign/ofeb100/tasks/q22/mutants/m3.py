# violates: failsafe_on_stale_or_unknown
def audit_confidence(payload):
    low, high = payload["reported_ci_ticks"]
    bad = payload["bootstrap_unit"] != "SESSION_BLOCK"
    return {"confidence_status":"CLAIM_UNSUPPORTED" if bad else "CLAIM_SUPPORTED_FOR_STATED_SCREEN","unsupported_step":"DEPENDENCE_MODEL" if bad else "NONE","needed_evidence":"RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP" if bad else "NONE","claim_confidence_bps":payload["claim_confidence_bps"],"reported_interval_ticks":[low,high],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","sample":{"events_n":payload["events_n"],"sessions_n":payload["sessions_n"],"tested_hypotheses_n":payload["tested_hypotheses_n"]}}
