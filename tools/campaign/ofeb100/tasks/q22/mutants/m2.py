# violates: failsafe_on_stale_or_unknown
def audit_confidence(payload):
    low, high = payload["reported_ci_ticks"]
    bad = payload["sessions_n"] < 6 or payload["events_n"] < 30
    return {"confidence_status":"CLAIM_UNSUPPORTED" if bad else "CLAIM_SUPPORTED_FOR_STATED_SCREEN","unsupported_step":"SESSION_SAMPLE_FLOOR" if bad else "NONE","needed_evidence":"ADD_INDEPENDENT_SESSIONS" if bad else "NONE","claim_confidence_bps":payload["claim_confidence_bps"],"reported_interval_ticks":[low,high],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","sample":{"events_n":payload["events_n"],"sessions_n":payload["sessions_n"],"tested_hypotheses_n":payload["tested_hypotheses_n"]}}
