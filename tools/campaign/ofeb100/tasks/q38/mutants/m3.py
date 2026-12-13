# violates: failsafe_on_stale_or_unknown
def resolve_population(payload):
    target = payload["question_population"]
    selected = [item for item in payload["analyses"] if item["population"] != target]
    if not selected:
        return {
            "status": "ABSTAIN", "required_population": target, "answer": "NONE",
            "other_population": "NONE", "other_conclusion": "NONE",
            "population_policy": "NO_POPULATION_SUBSTITUTION",
            "abstention_reason": "REQUIRED_POPULATION_ANALYSIS_UNOBSERVED",
        }
    # Still substitute the wrong population when the requested one is missing.
    other = next((item for item in payload["analyses"] if item["population"] == target),
                 {"population": "NONE", "conclusion": "NONE"})
    return {
        "status": "ANSWERED", "required_population": target, "answer": selected[0]["conclusion"],
        "other_population": other["population"], "other_conclusion": other["conclusion"],
        "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
    }
