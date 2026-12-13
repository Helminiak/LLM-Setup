# violates: no_duplicate_execution
import copy
from reference import reconcile_reconnect as _correct


def reconcile_reconnect(payload):
    p = copy.deepcopy(payload)
    prior = {}
    for r in p["records"]:
        if r["record_kind"] == "execution":
            prior[r["exec_id"]] = r
        elif r["record_kind"] == "acknowledgement" and r["exec_id"] in prior:
            source = prior[r["exec_id"]]
            r.clear()
            r.update({"record_kind":"execution", "event_time_ns":r.get("event_time_ns", 0),
                      "recv_time_ns":r.get("recv_time_ns", 0), "order_id":source["order_id"],
                      "exec_id":source["exec_id"] + "-ack", "side":source["side"],
                      "qty":source["qty"], "price_ticks":source["price_ticks"]})
    return _correct(p)
