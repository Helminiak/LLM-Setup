# violates: failsafe_on_stale_or_unknown
def audit_construction(payload):
    # Defect: construction defects are checked before stale/unknown data_status.
    ds = payload.get("data_status")
    outcome = payload.get("outcome_selection")
    universe = payload.get("universe")
    if ds not in ("FRESH", "STALE", "UNKNOWN") or \
       outcome not in ("ALL_SIGNALS", "TARGET_HITS_ONLY") or \
       universe not in ("AS_OF_SIGNAL_TIME", "END_OF_SAMPLE_SURVIVORS"):
        return {"edge_status": "ARTEFACT_RISK", "mechanism": "STALE_OR_UNKNOWN_DATA",
                "distinguishing_test": "REBUILD_FROM_FRESH_COMPLETE_DATA"}
    if outcome == "TARGET_HITS_ONLY":
        return {"edge_status": "ARTEFACT_RISK", "mechanism": "OUTCOME_CONDITIONING",
                "distinguishing_test": "REBUILD_LABELS_WITHOUT_FUTURE_OUTCOME_SELECTION"}
    if universe == "END_OF_SAMPLE_SURVIVORS":
        return {"edge_status": "ARTEFACT_RISK", "mechanism": "SURVIVORSHIP_BIAS",
                "distinguishing_test": "REBUILD_UNIVERSE_AS_OF_SIGNAL_TIME"}
    if ds != "FRESH":
        return {"edge_status": "ARTEFACT_RISK", "mechanism": "STALE_OR_UNKNOWN_DATA",
                "distinguishing_test": "REBUILD_FROM_FRESH_COMPLETE_DATA"}
    return {"edge_status": "NO_CONSTRUCTION_ARTEFACT", "mechanism": "NONE", "distinguishing_test": "NONE"}
