# violates: validation_precedence
def audit(packet):
    def early(code):
        return {"status": code, "rule_verdicts": [], "defects": [],
                "permissive_rules": [], "tight_rules": [],
                "total_leaks": 0, "total_false_rejects": 0, "net_bias": 0}

    rules_input = packet["rules"]
    probes_input = packet["probes"]

    if not rules_input:
        return early("invalid")
    seen_rules = set()
    declared_rule_ids = set()
    rule_rows = []
    for rule_id, leak_budget, tight_budget in rules_input:
        if rule_id <= 0 or (rule_id, leak_budget, tight_budget) in seen_rules:
            return early("invalid")
        if leak_budget < 0 or tight_budget < 0:
            return early("invalid")
        seen_rules.add((rule_id, leak_budget, tight_budget))
        declared_rule_ids.add(rule_id)
        rule_rows.append((rule_id, leak_budget, tight_budget))

    seen_probes = set()
    probe_rows = []
    for probe_id, rule_id, category, accepted in probes_input:
        if probe_id <= 0 or probe_id in seen_probes:
            return early("invalid")
        if rule_id not in declared_rule_ids:
            return early("invalid")
        if category not in ("violating", "conforming"):
            return early("invalid")
        if type(accepted) is not int or accepted not in (0, 1):
            return early("invalid")
        seen_probes.add(probe_id)
        probe_rows.append((probe_id, rule_id, category, accepted))

    if not probe_rows:
        return early("unprobed")

    stats = {rid: {"tested": 0, "leaks": 0, "false": 0,
                   "leak_ids": [], "false_ids": []}
             for rid, _, _ in rule_rows}
    for probe_id, rule_id, category, accepted in probe_rows:
        s = stats[rule_id]
        s["tested"] += 1
        if category == "violating" and accepted == 1:
            s["leaks"] += 1
            s["leak_ids"].append(probe_id)
        elif category == "conforming" and accepted == 0:
            s["false"] += 1
            s["false_ids"].append(probe_id)

    verdicts = []
    defects = []
    permissive = []
    tight = []
    total_leaks = 0
    total_false = 0
    for rule_id, leak_budget, tight_budget in sorted(rule_rows, key=lambda row: row[0]):
        s = stats[rule_id]
        leaks = s["leaks"]
        false_rejects = s["false"]
        total_leaks += leaks
        total_false += false_rejects
        is_permissive = leaks > leak_budget
        is_tight = false_rejects > tight_budget
        if s["tested"] == 0:
            verdict = "untested"
        elif is_permissive and is_tight:
            verdict = "both"
        elif is_permissive:
            verdict = "permissive"
        elif is_tight:
            verdict = "too_tight"
        else:
            verdict = "compliant"
        verdicts.append([rule_id, verdict, leaks, false_rejects, leaks - false_rejects])
        if is_permissive:
            permissive.append(rule_id)
            defects.append([rule_id, "permissive", min(s["leak_ids"])])
        if is_tight:
            tight.append(rule_id)
            defects.append([rule_id, "too_tight", min(s["false_ids"])])

    defects.sort(key=lambda row: (row[0], row[1]))

    if permissive and tight:
        status = "mixed"
    elif permissive:
        status = "permissive"
    elif tight:
        status = "too_tight"
    elif any(row[1] == "untested" for row in verdicts):
        status = "undetermined"
    else:
        status = "compliant"

    return {"status": status,
            "rule_verdicts": verdicts,
            "defects": defects,
            "permissive_rules": permissive,
            "tight_rules": tight,
            "total_leaks": total_leaks,
            "total_false_rejects": total_false,
            "net_bias": total_leaks - total_false}