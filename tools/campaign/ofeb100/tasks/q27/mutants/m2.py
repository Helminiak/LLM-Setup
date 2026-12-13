# violates: partial_fill_correctness
import copy
from reference import reconcile_cancel_replace as _correct


def reconcile_cancel_replace(payload):
    out = _correct(copy.deepcopy(payload))
    for e in payload["events"]:
        if e["kind"] == "REPLACE_ACK":
            out["working_qty"] = e["venue_remaining_qty"]
            if out["working_qty"]:
                out["order_status"] = "WORKING"
            break
    return out
