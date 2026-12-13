# violates: no_entry_invalid_state

def reconcile(data):
    return {
        "action": "send",
        "reason": "approved",
        "position_qty": 0,
        "position_adjustment_qty": -data["local_position_qty"],
        "buy_leaves_qty": 0,
        "sell_leaves_qty": 0,
        "send_qty": data["intent"]["qty"],
    }
