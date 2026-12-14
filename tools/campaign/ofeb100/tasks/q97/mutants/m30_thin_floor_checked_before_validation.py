# violates: input_validation, sample_floors_thin
_KEYS = ("selection_sample", "evaluation_sample", "candidates", "judged_score",
         "min_selection_samples", "min_evaluation_samples", "max_gap_cents",
         "reported_basis")
_BASES = ("out_of_sample", "contaminated")


def _is_int(x):
    return type(x) is int


def _early(status, reason):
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


def _sample_ok(xs):
    if type(xs) is not list or not xs:
        return False
    seen = set()
    for x in xs:
        if not _is_int(x) or x < 1 or x in seen:
            return False
        seen.add(x)
    return True


def _valid(packet):
    if type(packet) is not dict:
        return False
    if set(packet.keys()) != set(_KEYS):
        return False
    if not _sample_ok(packet["selection_sample"]):
        return False
    if not _sample_ok(packet["evaluation_sample"]):
        return False
    cands = packet["candidates"]
    if type(cands) is not list or not cands:
        return False
    seen_ids = set()
    for cand in cands:
        if type(cand) is not list or len(cand) != 2:
            return False
        pid, score = cand
        if not _is_int(pid) or pid < 0 or pid in seen_ids:
            return False
        seen_ids.add(pid)
        if not _is_int(score):
            return False
    for name in ("min_selection_samples", "min_evaluation_samples"):
        if not _is_int(packet[name]) or packet[name] < 1:
            return False
    if not _is_int(packet["max_gap_cents"]) or packet["max_gap_cents"] < 0:
        return False
    if not _is_int(packet["judged_score"]):
        return False
    reported = packet["reported_basis"]
    if type(reported) is not str or reported not in _BASES:
        return False
    return True


def evaluate(packet):
    if type(packet) is dict:
        _sel = packet.get("selection_sample")
        _ev = packet.get("evaluation_sample")
        _m1 = packet.get("min_selection_samples")
        _m2 = packet.get("min_evaluation_samples")
        if _sample_ok(_sel) and _sample_ok(_ev) and _is_int(_m1) and _m1 >= 1 and _is_int(_m2) and _m2 >= 1:
            if len(_sel) < _m1 or len(_ev) < _m2:
                return _early("thin", "sample_floor")
    if not _valid(packet):
        return _early("invalid", "invalid")

    sel = packet["selection_sample"]
    ev = packet["evaluation_sample"]
    selection_count = len(sel)
    evaluation_count = len(ev)
    if (selection_count < packet["min_selection_samples"]
            or evaluation_count < packet["min_evaluation_samples"]):
        return _early("thin", "sample_floor")

    best_id = None
    best_score = None
    for pid, score in packet["candidates"]:
        if (best_score is None or score > best_score
                or (score == best_score and pid < best_id)):
            best_id = pid
            best_score = score
    tie_count = 0
    for pid, score in packet["candidates"]:
        if score == best_score:
            tie_count += 1

    overlap_count = len(set(sel) & set(ev))
    measured_basis = "contaminated" if overlap_count > 0 else "out_of_sample"
    overfit_gap = best_score - packet["judged_score"]
    gap_sign = (overfit_gap > 0) - (overfit_gap < 0)
    if measured_basis == "contaminated":
        assessment = "confounded"
    elif overfit_gap <= packet["max_gap_cents"]:
        assessment = "generalises"
    else:
        assessment = "overfit"

    reported = packet["reported_basis"]
    if reported == "out_of_sample" and measured_basis != "out_of_sample":
        status, reason, accepted = "rejected", "contamination_unreported", 0
    elif reported == measured_basis:
        status, reason, accepted = "accepted", "ok", 1
    else:
        status, reason, accepted = "rejected", "basis_mismatch", 0

    return {
        "status": status,
        "reason": reason,
        "measured_basis": measured_basis,
        "measured_assessment": assessment,
        "report_accepted": accepted,
        "selection_count": selection_count,
        "evaluation_count": evaluation_count,
        "overlap_count": overlap_count,
        "selected_param_id": best_id,
        "selected_tune_score": best_score,
        "tie_count": tie_count,
        "judged_score": packet["judged_score"],
        "overfit_gap": overfit_gap,
        "gap_sign": gap_sign,
    }
