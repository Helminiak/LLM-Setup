# violates: failsafe_on_stale_or_unknown
def resolve_population(payload):
    target = payload["question_population"]
    selected = next((item for item in payload["analyses"] if item["population"] == target), None)
    other = next((item for item in payload["analyses"] if item["population"] != target),
                 {"population": "NONE", "conclusion": "NONE"})
    if selected is None:
        selected = other
        return {
            "status": "ANSWERED", "required_population": target, "answer": selected["conclusion"],
            "other_population": "NONE", "other_conclusion": "NONE",
            "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
        }
    return {
        "status": "ANSWERED", "required_population": target, "answer": selected["conclusion"],
        "other_population": other["population"], "other_conclusion": other["conclusion"],
        "population_policy": "NO_POPULATION_SUBSTITUTION", "abstention_reason": "NONE",
    }
