def reconcile_feed(payload):
    states = {}
    seen = set()
    duplicate_count = 0
    for rec in payload["records"]:
        if rec["event_id"] in seen:
            duplicate_count += 1
            continue
        seen.add(rec["event_id"])
        old = states.get(rec["identity"])
        newer = old is None or rec["revision"] > old[0]
        same_authority = (old is not None and rec["revision"] == old[0]
                          and rec["kind"] == "CORRECTION" and rec["authoritative"]
                          and not old[3])
        if newer or same_authority:
            states[rec["identity"]] = (rec["revision"], rec["value"], rec["kind"], rec["authoritative"])
    present = {rec["sequence"] for rec in payload["records"]}
    if present:
        gaps = [seq for seq in range(payload["start_sequence"], max(present) + 1) if seq not in present]
    else:
        gaps = []
    final = [[identity, states[identity][0], states[identity][1]] for identity in sorted(states)]
    return {
        "final": final,
        "duplicate_count": duplicate_count,
        "corrections_applied": sum(1 for state in states.values() if state[2] == "CORRECTION" and state[3]),
        "gap_sequences": gaps,
        "gap_status": "UNRESOLVED_GAP" if gaps else "NO_GAP",
    }
