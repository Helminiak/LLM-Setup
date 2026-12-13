# violates: emergency_inhibition
import copy
from reference import reconcile_reconnect as _correct


def reconcile_reconnect(payload):
    out = _correct(copy.deepcopy(payload))
    if any(r["record_kind"] == "market" and r["event_time_ns"] >= payload["as_of_time_ns"] - payload["market_max_age_ns"]
           for r in payload["records"]):
        out["emergency_state"] = "CLEAR"
        out["safe_to_trade"] = all(x["state"] != "UNKNOWN" for x in out["order_states"])
    return out
