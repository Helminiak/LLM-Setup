def audit_construction(payload):
    rules = (
        (payload.get("data_status") != "FRESH"
         or payload.get("outcome_selection") not in ("ALL_SIGNALS", "TARGET_HITS_ONLY")
         or payload.get("universe") not in ("AS_OF_SIGNAL_TIME", "END_OF_SAMPLE_SURVIVORS"),
         "STALE_OR_UNKNOWN_DATA", "REBUILD_FROM_FRESH_COMPLETE_DATA"),
        (payload["outcome_selection"] == "TARGET_HITS_ONLY",
         "OUTCOME_CONDITIONING", "REBUILD_LABELS_WITHOUT_FUTURE_OUTCOME_SELECTION"),
        (payload["universe"] == "END_OF_SAMPLE_SURVIVORS",
         "SURVIVORSHIP_BIAS", "REBUILD_UNIVERSE_AS_OF_SIGNAL_TIME"),
    )
    found = next((rule[1:] for rule in rules if rule[0]), ("NONE", "NONE"))
    defective = found[0] != "NONE"
    return {
        "edge_status": "ARTEFACT_RISK" if defective else "NO_CONSTRUCTION_ARTEFACT",
        "mechanism": found[0],
        "distinguishing_test": found[1],
    }
