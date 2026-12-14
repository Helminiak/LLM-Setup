# violates: failsafe_on_stale_or_unknown
def audit_construction(payload):
    # Defect: unrecognised selection/universe values are reported clean.
    if payload.get("data_status") != "FRESH":
        return {"edge_status": "ARTEFACT_RISK", "mechanism": "STALE_OR_UNKNOWN_DATA",
                "distinguishing_test": "REBUILD_FROM_FRESH_COMPLETE_DATA"}
    if payload.get("outcome_selection") == "TARGET_HITS_ONLY":
        return {"edge_status": "ARTEFACT_RISK", "mechanism": "OUTCOME_CONDITIONING",
                "distinguishing_test": "REBUILD_LABELS_WITHOUT_FUTURE_OUTCOME_SELECTION"}
    if payload.get("universe") == "END_OF_SAMPLE_SURVIVORS":
        return {"edge_status": "ARTEFACT_RISK", "mechanism": "SURVIVORSHIP_BIAS",
                "distinguishing_test": "REBUILD_UNIVERSE_AS_OF_SIGNAL_TIME"}
    return {"edge_status": "NO_CONSTRUCTION_ARTEFACT", "mechanism": "NONE", "distinguishing_test": "NONE"}
