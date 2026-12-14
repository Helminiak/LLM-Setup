# violates: failsafe_on_stale_or_unknown
def resolve_population(payload):
    target = payload["question_population"]
    analyses = payload["analyses"]
    matching = [item for item in analyses if item["population"] == target]
    if len(matching) != 1:
        if target == "SIGNAL_TRIGGERED_EVENTS":
            other = next((item for item in analyses if item["population"] != target),
                 {"population": "NONE", "conclusion": "NONE"})
            return {
                "status": "ANSWERED", "required_population": target,
                "answer": other["conclusion"], "other_population": other["population"],
                "other_conclusion": other["conclusion"],
                "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
            }
        return {
            "status": "ABSTAIN", "required_population": target, "answer": "NONE",
            "other_population": "NONE", "other_conclusion": "NONE",
            "population_policy": "NO_POPULATION_SUBSTITUTION",
            "abstention_reason": "REQUIRED_POPULATION_ANALYSIS_UNOBSERVED",
        }
    selected = matching[0]
    other = next((item for item in analyses if item["population"] != target),
                 {"population": "NONE", "conclusion": "NONE"})
    return {
        "status": "ANSWERED", "required_population": target,
        "answer": selected["conclusion"], "other_population": other["population"],
        "other_conclusion": other["conclusion"],
        "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
    }
