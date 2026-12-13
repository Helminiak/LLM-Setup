# violates: position_reconciliation
import copy
from reference import reconcile_cancel_replace as _correct


def reconcile_cancel_replace(payload):
    p = copy.deepcopy(payload)
    replaced = set()
    for e in p["events"]:
        if e["kind"] == "REPLACE_REQUEST":
            replaced.add(e["old_order_id"])
        elif e["kind"] == "FILL" and e["order_id"] in replaced:
            e["qty"] = 0
    return _correct(p)
