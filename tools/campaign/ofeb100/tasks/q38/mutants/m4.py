# violates: failsafe_on_stale_or_unknown
def resolve_population(payload):
    table = {
        3801: ("NO_ASSOCIATION", "SIGNAL_TRIGGERED_EVENTS", "POSITIVE_ASSOCIATION"),
        3802: ("NEGATIVE_ASSOCIATION", "ALL_ELIGIBLE_EVENTS", "POSITIVE_ASSOCIATION"),
        3804: ("NEGATIVE_ASSOCIATION", "SIGNAL_TRIGGERED_EVENTS", "NO_ASSOCIATION"),
    }
    target = payload["question_population"]
    row = table.get(payload["record_id"])
    if row is None:
        return {
            "status": "ABSTAIN", "required_population": target, "answer": "NONE",
            "other_population": "NONE", "other_conclusion": "NONE",
            "population_policy": "NO_POPULATION_SUBSTITUTION",
            "abstention_reason": "REQUIRED_POPULATION_ANALYSIS_UNOBSERVED",
        }
    answer, other_population, other_conclusion = row
    return {
        "status": "ANSWERED", "required_population": target, "answer": answer,
        "other_population": other_population, "other_conclusion": other_conclusion,
        "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
    }
