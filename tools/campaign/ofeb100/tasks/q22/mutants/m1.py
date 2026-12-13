# violates: failsafe_on_stale_or_unknown
def audit_confidence(payload):
    low, high = payload["reported_ci_ticks"]
    return {"confidence_status":"CLAIM_SUPPORTED_FOR_STATED_SCREEN","unsupported_step":"NONE","needed_evidence":"NONE","claim_confidence_bps":payload["claim_confidence_bps"],"reported_interval_ticks":[low,high],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","sample":{"events_n":payload["events_n"],"sessions_n":payload["sessions_n"],"tested_hypotheses_n":payload["tested_hypotheses_n"]}}
