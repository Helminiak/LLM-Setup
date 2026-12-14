# violates: position_reconciliation
def reconcile_feed(payload):
    # Defect: corrections_applied counts distinct authoritative correction packets, not final identities.
    seen = set()
    corrections = 0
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
        if rec["kind"] == "CORRECTION" and rec["authoritative"]:
            corrections += 1
        if current is None:
            states[identity] = [rec["revision"], rec["value"]]
        elif rec["kind"] == "CORRECTION" and rec["authoritative"] and rec["revision"] > current[0]:
            states[identity] = [rec["revision"], rec["value"]]
    sequences = [rec["sequence"] for rec in payload["records"]]
    gaps = [] if not sequences else [n for n in range(payload["start_sequence"], max(sequences) + 1) if n not in sequences]
    final = [[identity, states[identity][0], states[identity][1]] for identity in sorted(states)]
    return {
        "final": final, "duplicate_count": duplicate_count, "corrections_applied": corrections,
        "gap_sequences": gaps, "gap_status": "NO_GAP" if not gaps else "UNRESOLVED_GAP",
    }
