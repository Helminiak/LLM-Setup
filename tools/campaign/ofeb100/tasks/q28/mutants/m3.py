# violates: position_reconciliation
import copy
from reference import reconcile_reconnect as _correct


def reconcile_reconnect(payload):
    p = copy.deepcopy(payload)
    for r in p["records"]:
        if r["record_kind"] == "execution" and r["event_time_ns"] < p["as_of_time_ns"] - p["market_max_age_ns"]:
            r["qty"] = 0
    return _correct(p)
