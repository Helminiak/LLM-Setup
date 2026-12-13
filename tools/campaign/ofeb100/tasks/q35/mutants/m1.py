# violates: no_duplicate_execution
def reconcile_feed(payload):
    states = {}
    for rec in payload["records"]:
        states[rec["identity"]] = [rec["identity"], rec["revision"], rec["value"]]
    seqs = [rec["sequence"] for rec in payload["records"]]
    gaps = [] if not seqs else [n for n in range(payload["start_sequence"], max(seqs) + 1) if n not in seqs]
    return {"final":[states[k] for k in sorted(states)],"duplicate_count":0,"corrections_applied":sum(1 for r in states.values() if r[1]>1),"gap_sequences":gaps,"gap_status":"UNRESOLVED_GAP" if gaps else "NO_GAP"}
