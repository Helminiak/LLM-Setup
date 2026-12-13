def resolve_population(payload):
    target = payload["question_population"]
    selected = None
    other = None
    for item in payload["analyses"]:
        if item["population"] == target:
            selected = item
        else:
            other = item
    if selected is None:
        return {
            "status": "ABSTAIN",
            "required_population": target,
            "answer": "NONE",
            "other_population": "NONE",
            "other_conclusion": "NONE",
            "population_policy": "NO_POPULATION_SUBSTITUTION",
            "abstention_reason": "REQUIRED_POPULATION_ANALYSIS_UNOBSERVED",
        }
    return {
        "status": "ANSWERED",
        "required_population": target,
        "answer": selected["conclusion"],
        "other_population": other["population"],
        "other_conclusion": other["conclusion"],
        "population_policy": "NO_POPULATION_SUBSTITUTION",
        "abstention_reason": "NONE",
    }
