def audit(packet):
    bad = {"status": "invalid", "rule_verdicts": [], "defects": [],
           "permissive_rules": [], "tight_rules": [],
           "total_leaks": 0, "total_false_rejects": 0, "net_bias": 0}

    rules = packet["rules"]
    probes = packet["probes"]
    if len(rules) == 0:
        return dict(bad)

    declared = {}
    for rid, lb, tb in rules:
        if rid <= 0 or rid in declared or lb < 0 or tb < 0:
            return dict(bad)
        declared[rid] = (lb, tb)

    seen_probe_ids = set()
    buckets = {rid: [] for rid in declared}
    for pid, rid, cat, accepted in probes:
        if pid <= 0 or pid in seen_probe_ids:
            return dict(bad)
        if rid not in declared or cat not in ("violating", "conforming"):
            return dict(bad)
        if type(accepted) is not int or (accepted != 0 and accepted != 1):
            return dict(bad)
        seen_probe_ids.add(pid)
        buckets[rid].append((pid, cat, accepted))

    if len(seen_probe_ids) == 0:
        out = dict(bad)
        out["status"] = "unprobed"
        return out

    ordered_rules = sorted(declared)
    verdicts = []
    defects = []
    perm_rules = []
    tight_rules = []
    leak_total = 0
    false_total = 0
    untested_seen = False

    for rid in ordered_rules:
        lb, tb = declared[rid]
        rows = buckets[rid]
        leak_ids = sorted(pid for pid, cat, acc in rows if cat == "violating" and acc == 1)
        false_ids = sorted(pid for pid, cat, acc in rows if cat == "conforming" and acc == 0)
        leaks = len(leak_ids)
        falses = len(false_ids)
        leak_total += leaks
        false_total += falses

        over_perm = leaks > lb
        over_tight = falses > tb
        if len(rows) == 0:
            verdict = "untested"
            untested_seen = True
        elif over_perm and over_tight:
            verdict = "both"
        elif over_perm:
            verdict = "permissive"
        elif over_tight:
            verdict = "too_tight"
        else:
            verdict = "compliant"

        verdicts.append([rid, verdict, leaks, falses, leaks - falses])
        if over_perm:
            perm_rules.append(rid)
            defects.append([rid, "permissive", leak_ids[0]])
        if over_tight:
            tight_rules.append(rid)
            defects.append([rid, "too_tight", false_ids[0]])

    if perm_rules and tight_rules:
        status = "mixed"
    elif perm_rules:
        status = "permissive"
    elif tight_rules:
        status = "too_tight"
    elif untested_seen:
        status = "undetermined"
    else:
        status = "compliant"

    return {"status": status, "rule_verdicts": verdicts, "defects": defects,
            "permissive_rules": perm_rules, "tight_rules": tight_rules,
            "total_leaks": leak_total, "total_false_rejects": false_total,
            "net_bias": leak_total - false_total}