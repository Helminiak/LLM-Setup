def reconcile_feed(payload):
    seen = set()
    states = {}
    duplicate_count = 0
    for rec in payload["records"]:
        event_id = rec["event_id"]
        if event_id in seen:
            duplicate_count += 1
            continue
        seen.add(event_id)
        identity = rec["identity"]
        current = states.get(identity)
        if current is None or rec["revision"] > current["revision"]:
            states[identity] = {
                "revision": rec["revision"],
                "value": rec["value"],
                "kind": rec["kind"],
                "authoritative": rec["authoritative"],
            }
        elif (rec["revision"] == current["revision"] and rec["kind"] == "CORRECTION"
              and rec["authoritative"] and not current["authoritative"]):
            states[identity] = {
                "revision": rec["revision"],
                "value": rec["value"],
                "kind": rec["kind"],
                "authoritative": rec["authoritative"],
            }

    sequences = [rec["sequence"] for rec in payload["records"]]
    if sequences:
        upper = max(sequences)
        gaps = [n for n in range(payload["start_sequence"], upper + 1) if n not in sequences]
    else:
        gaps = []
    final = [[identity, states[identity]["revision"], states[identity]["value"]]
             for identity in sorted(states)]
    corrections = sum(1 for state in states.values()
                      if state["kind"] == "CORRECTION" and state["authoritative"])
    return {
        "final": final,
        "duplicate_count": duplicate_count,
        "corrections_applied": corrections,
        "gap_sequences": gaps,
        "gap_status": "NO_GAP" if not gaps else "UNRESOLVED_GAP",
    }
