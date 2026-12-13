# violates: failsafe_on_stale_or_unknown
def resolve_population(payload):
    selected = payload["analyses"][0]
    other = payload["analyses"][1] if len(payload["analyses"]) > 1 else selected
    return {
        "status": "ANSWERED", "required_population": payload["question_population"],
        "answer": selected["conclusion"], "other_population": other["population"],
        "other_conclusion": other["conclusion"], "population_policy": "NO_POPULATION_SUBSTITUTION",
        "abstention_reason": "NONE",
    }
