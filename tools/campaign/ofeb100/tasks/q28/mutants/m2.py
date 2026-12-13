# violates: failsafe_on_stale_or_unknown
import copy
from reference import reconcile_reconnect as _correct


def reconcile_reconnect(payload):
    out = _correct(copy.deepcopy(payload))
    for item in out["order_states"]:
        if item["state"] == "UNKNOWN":
            item["state"] = "WORKING"
            item["working_qty"] = 1
    out["working_qty"] = sum(x["working_qty"] for x in out["order_states"])
    out["safe_to_trade"] = out["emergency_state"] == "CLEAR"
    return out
