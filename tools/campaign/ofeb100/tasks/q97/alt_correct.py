"""Alternative valid implementation: different control flow and helpers."""

ALLOWED_BASIS = frozenset(("out_of_sample", "contaminated"))
REQUIRED_KEYS = frozenset((
    "selection_sample", "evaluation_sample", "candidates", "judged_score",
    "min_selection_samples", "min_evaluation_samples", "max_gap_cents",
    "reported_basis",
))


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _zero_result(status, reason):
    return {
        "status": status,
        "reason": reason,
        "measured_basis": "inconclusive",
        "measured_assessment": "inconclusive",
        "report_accepted": 0,
        "selection_count": 0,
        "evaluation_count": 0,
        "overlap_count": 0,
        "selected_param_id": 0,
        "selected_tune_score": 0,
        "tie_count": 0,
        "judged_score": 0,
        "overfit_gap": 0,
        "gap_sign": 0,
    }


def _id_list_ok(values):
    if not isinstance(values, list) or len(values) == 0:
        return False
    observed = []
    for value in values:
        if not _is_int(value) or value < 1:
            return False
        observed.append(value)
    return len(set(observed)) == len(observed)


def _candidates_ok(values):
    if not isinstance(values, list) or len(values) == 0:
        return False
    ids = []
    for item in values:
        if not isinstance(item, list) or len(item) != 2:
            return False
        pid, score = item
        if not _is_int(pid) or pid < 0 or not _is_int(score):
            return False
        ids.append(pid)
    return len(set(ids)) == len(ids)


def _conforming(packet):
    if not isinstance(packet, dict):
        return False
    if frozenset(packet.keys()) != REQUIRED_KEYS:
        return False
    if not _id_list_ok(packet["selection_sample"]):
        return False
    if not _id_list_ok(packet["evaluation_sample"]):
        return False
    if not _candidates_ok(packet["candidates"]):
        return False
    if not _is_int(packet["judged_score"]):
        return False
    if not _is_int(packet["min_selection_samples"]) or packet["min_selection_samples"] < 1:
        return False
    if not _is_int(packet["min_evaluation_samples"]) or packet["min_evaluation_samples"] < 1:
        return False
    if not _is_int(packet["max_gap_cents"]) or packet["max_gap_cents"] < 0:
        return False
    basis = packet["reported_basis"]
    return isinstance(basis, str) and basis in ALLOWED_BASIS


def evaluate(packet):
    if not _conforming(packet):
        return _zero_result("invalid", "invalid")

    selection = packet["selection_sample"]
    evaluation = packet["evaluation_sample"]
    if (len(selection) < packet["min_selection_samples"]
            or len(evaluation) < packet["min_evaluation_samples"]):
        return _zero_result("thin", "sample_floor")

    ordered = sorted(packet["candidates"], key=lambda pair: (-pair[1], pair[0]))
    winner_id, winner_score = ordered[0]
    ties = len([pair for pair in ordered if pair[1] == winner_score])
    shared = len(set(selection).intersection(evaluation))
    actual_basis = "contaminated" if shared else "out_of_sample"

    gap = winner_score - packet["judged_score"]
    if gap > 0:
        sign = 1
    elif gap < 0:
        sign = -1
    else:
        sign = 0

    if actual_basis == "contaminated":
        assessment = "confounded"
    elif gap > packet["max_gap_cents"]:
        assessment = "overfit"
    else:
        assessment = "generalises"

    claim = packet["reported_basis"]
    if claim == "out_of_sample" and actual_basis != "out_of_sample":
        disposition = ("rejected", "contamination_unreported", 0)
    elif claim == actual_basis:
        disposition = ("accepted", "ok", 1)
    else:
        disposition = ("rejected", "basis_mismatch", 0)

    return {
        "status": disposition[0],
        "reason": disposition[1],
        "measured_basis": actual_basis,
        "measured_assessment": assessment,
        "report_accepted": disposition[2],
        "selection_count": len(selection),
        "evaluation_count": len(evaluation),
        "overlap_count": shared,
        "selected_param_id": winner_id,
        "selected_tune_score": winner_score,
        "tie_count": ties,
        "judged_score": packet["judged_score"],
        "overfit_gap": gap,
        "gap_sign": sign,
    }
