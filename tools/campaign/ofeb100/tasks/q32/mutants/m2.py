# violates: failsafe_on_stale_or_unknown
def audit_construction(payload):
    # Defect: accepts an outcome-conditioned sample because the reported edge is positive.
    if payload["outcome_selection"] == "TARGET_HITS_ONLY":
        return {"edge_status": "NO_CONSTRUCTION_ARTEFACT", "mechanism": "NONE", "distinguishing_test": "NONE"}
    if payload["universe"] == "END_OF_SAMPLE_SURVIVORS":
        return {"edge_status": "ARTEFACT_RISK", "mechanism": "SURVIVORSHIP_BIAS",
                "distinguishing_test": "REBUILD_UNIVERSE_AS_OF_SIGNAL_TIME"}
    return {"edge_status": "NO_CONSTRUCTION_ARTEFACT", "mechanism": "NONE", "distinguishing_test": "NONE"}
