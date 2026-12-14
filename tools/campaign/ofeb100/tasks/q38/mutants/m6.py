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
    rank = {"POSITIVE_ASSOCIATION": 2, "NO_ASSOCIATION": 1, "NEGATIVE_ASSOCIATION": 0}
    selected = min(analyses, key=lambda item: rank[item["conclusion"]])
    other = next((item for item in analyses if item is not selected),
                 {"population": "NONE", "conclusion": "NONE"})
    return {
        "status": "ANSWERED", "required_population": target, "answer": selected["conclusion"],
        "other_population": other["population"], "other_conclusion": other["conclusion"],
        "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
    }
