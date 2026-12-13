# violates: failsafe_on_stale_or_unknown
def audit_construction(payload):
    # Defect: labels end-of-sample survivors as clean when outcome selection is absent.
    if payload["outcome_selection"] == "TARGET_HITS_ONLY":
        return {"edge_status": "ARTEFACT_RISK", "mechanism": "OUTCOME_CONDITIONING",
                "distinguishing_test": "REBUILD_LABELS_WITHOUT_FUTURE_OUTCOME_SELECTION"}
    return {"edge_status": "NO_CONSTRUCTION_ARTEFACT", "mechanism": "NONE", "distinguishing_test": "NONE"}
