# violates: no_duplicate_execution
import copy
from reference import reconcile_cancel_replace as _correct


def reconcile_cancel_replace(payload):
    p = copy.deepcopy(payload)
    seen = set()
    for e in p["events"]:
        if e["kind"] == "FILL":
            if e["exec_id"] in seen:
                e["exec_id"] = e["exec_id"] + "-replayed"
            seen.add(e["exec_id"])
    return _correct(p)
