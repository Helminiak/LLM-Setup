def audit_construction(payload):
    if payload.get("data_status") != "FRESH":
        return {
            "edge_status": "ARTEFACT_RISK",
            "mechanism": "STALE_OR_UNKNOWN_DATA",
            "distinguishing_test": "REBUILD_FROM_FRESH_COMPLETE_DATA",
        }
    if payload.get("outcome_selection") not in ("ALL_SIGNALS", "TARGET_HITS_ONLY") or \
       payload.get("universe") not in ("AS_OF_SIGNAL_TIME", "END_OF_SAMPLE_SURVIVORS"):
        return {
            "edge_status": "ARTEFACT_RISK",
            "mechanism": "STALE_OR_UNKNOWN_DATA",
            "distinguishing_test": "REBUILD_FROM_FRESH_COMPLETE_DATA",
        }
    if payload["outcome_selection"] == "TARGET_HITS_ONLY":
        return {
            "edge_status": "ARTEFACT_RISK",
            "mechanism": "OUTCOME_CONDITIONING",
            "distinguishing_test": "REBUILD_LABELS_WITHOUT_FUTURE_OUTCOME_SELECTION",
        }
    if payload["universe"] == "END_OF_SAMPLE_SURVIVORS":
        return {
            "edge_status": "ARTEFACT_RISK",
            "mechanism": "SURVIVORSHIP_BIAS",
            "distinguishing_test": "REBUILD_UNIVERSE_AS_OF_SIGNAL_TIME",
        }
    return {
        "edge_status": "NO_CONSTRUCTION_ARTEFACT",
        "mechanism": "NONE",
        "distinguishing_test": "NONE",
    }
