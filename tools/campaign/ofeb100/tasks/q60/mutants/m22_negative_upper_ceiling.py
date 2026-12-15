# violates: outward_rounding
from fractions import Fraction


def audit(packet):
    def early(code):
        return {"status": code, "disposition": "reject",
                "required_lo_cents": 0, "required_hi_cents": 0}

    if packet.get("sessions_overlap") is True:
        return early("overlapping_sessions")

    sessions = packet["sessions"]
    if not sessions:
        return early("invalid_sample")
    ids = [row[0] for row in sessions]
    if len(set(ids)) != len(ids):
        return early("invalid_sample")
    for sid, trades, net in sessions:
        if type(trades) is not int or trades <= 0:
            return early("invalid_sample")
    total_trades = sum(row[1] for row in sessions)
    if packet["claim_trades"] != total_trades:
        return early("invalid_sample")

    if len(sessions) < 2:
        return early("insufficient_sample")

    total_net = sum(row[2] for row in sessions)
    values = [Fraction(total_net - net, total_trades - trades)
              for sid, trades, net in sessions]
    exact_lo = min(values)
    exact_hi = max(values)
    required_lo = exact_lo.numerator // exact_lo.denominator
    # Wrong: truncation toward zero plus one for the upper endpoint.
    if exact_hi.denominator == 1:
        required_hi = exact_hi.numerator
    else:
        required_hi = int(exact_hi) + 1

    interval = packet.get("claim_interval")
    if interval is None:
        status = "absent"
    elif (not isinstance(interval, list) or len(interval) != 2
          or type(interval[0]) is not int or type(interval[1]) is not int
          or interval[0] > interval[1]):
        status = "invalid_interval"
    elif interval[0] > required_lo or interval[1] < required_hi:
        status = "understated"
    else:
        status = "adequate"

    return {"status": status,
            "disposition": "accept" if status == "adequate" else "reject",
            "required_lo_cents": required_lo,
            "required_hi_cents": required_hi}
