# violates: position_reconciliation, no_duplicate_execution
def reconcile_feed(payload):
    seen = set()
    states = {}
    for rec in payload["records"]:
        if rec["event_id"] in seen:
            continue
        seen.add(rec["event_id"])
        if rec["identity"] not in states:
            states[rec["identity"]] = [rec["identity"], rec["revision"], rec["value"]]
    seqs = [r["sequence"] for r in payload["records"]]
    gaps = [] if not seqs else [n for n in range(payload["start_sequence"], max(seqs) + 1) if n not in seqs]
    return {"final":[states[k] for k in sorted(states)],"duplicate_count":0,"corrections_applied":0,"gap_sequences":gaps,"gap_status":"NO_GAP"}
