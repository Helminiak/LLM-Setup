def resolve_population(payload):
    target = payload["question_population"]
    selected = None
    other = None
    match_count = 0
    for item in payload["analyses"]:
        if item["population"] == target:
            selected = item
            match_count += 1
        else:
            other = item
    if match_count != 1:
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
        "other_population": other["population"] if other else "NONE",
        "other_conclusion": other["conclusion"] if other else "NONE",
        "population_policy": "NO_POPULATION_SUBSTITUTION",
        "abstention_reason": "NONE",
    }
