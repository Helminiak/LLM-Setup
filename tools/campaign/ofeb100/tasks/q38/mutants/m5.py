# violates: failsafe_on_stale_or_unknown
def resolve_population(payload):
    target = payload["question_population"]
    analyses = payload["analyses"]
    if not any(item["population"] == target for item in analyses):
        return {
            "status": "ABSTAIN", "required_population": target, "answer": "NONE",
            "other_population": "NONE", "other_conclusion": "NONE",
            "population_policy": "NO_POPULATION_SUBSTITUTION",
            "abstention_reason": "REQUIRED_POPULATION_ANALYSIS_UNOBSERVED",
        }
    positive = [item for item in analyses if item["conclusion"] == "POSITIVE_ASSOCIATION"]
    nonpositive = [item for item in analyses if item["conclusion"] != "POSITIVE_ASSOCIATION"]
    selected = nonpositive[0]
    other = positive[0] if positive else next((item for item in analyses if item is not selected),
                                             {"population": "NONE", "conclusion": "NONE"})
    return {
        "status": "ANSWERED", "required_population": target, "answer": selected["conclusion"],
        "other_population": other["population"], "other_conclusion": other["conclusion"],
        "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
    }
