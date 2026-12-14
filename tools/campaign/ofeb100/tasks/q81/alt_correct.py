NAMES = ("leg", "side", "ticks")
RELATIONS = {
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    "<": lambda a, b: a < b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b,
}
TICK_CENTS = {0: 1250, 1: 250}
BLANK = {"status": "invalid", "defect": "none", "witness": [], "witness_clause": 0,
         "observed": 0, "expected": 0, "inconsistent_tests": [],
         "tests_blessing_defect": 0, "violating_inputs": 0, "untested_min": []}


def _plain_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _tree_wellformed(node):
    if not isinstance(node, list) or len(node) == 0 or not isinstance(node[0], str):
        return False
    kind = node[0]
    if kind == "k":
        return len(node) == 2 and _plain_int(node[1])
    if kind == "v":
        return len(node) == 2 and node[1] in NAMES
    if kind == "neg":
        return len(node) == 2 and _tree_wellformed(node[1])
    if kind in ("add", "mul"):
        return len(node) == 3 and _tree_wellformed(node[1]) and _tree_wellformed(node[2])
    return False


def _value(node, point):
    kind = node[0]
    if kind == "k":
        return node[1]
    if kind == "v":
        return point[node[1]]
    if kind == "neg":
        return 0 - _value(node[1], point)
    left = _value(node[1], point)
    right = _value(node[2], point)
    return left + right if kind == "add" else left * right


def _admissible(packet):
    if not isinstance(packet, dict) or sorted(packet) != ["clauses", "domain", "tests"]:
        return None
    box = packet["domain"]
    if not isinstance(box, dict) or sorted(box) != ["ticks_hi", "ticks_lo"]:
        return None
    lo, hi = box["ticks_lo"], box["ticks_hi"]
    if not (_plain_int(lo) and _plain_int(hi)) or lo < -10000 or hi > 10000 or lo > hi:
        return None
    programs = packet["clauses"]
    if not isinstance(programs, list) or len(programs) == 0:
        return None
    ids = set()
    for entry in programs:
        if not isinstance(entry, list) or len(entry) != 3:
            return None
        ident, tests, result = entry
        if not _plain_int(ident) or ident < 1 or ident in ids:
            return None
        ids.add(ident)
        if not isinstance(tests, list):
            return None
        for item in tests:
            if not isinstance(item, list) or len(item) != 3:
                return None
            name, relation, bound = item
            if name not in NAMES or relation not in RELATIONS or not _plain_int(bound):
                return None
        if not _tree_wellformed(result):
            return None
    checks = packet["tests"]
    if not isinstance(checks, list):
        return None
    tids = set()
    for row in checks:
        if not isinstance(row, list) or len(row) != 3:
            return None
        ident, point, reported = row
        if not _plain_int(ident) or ident < 1 or ident in tids:
            return None
        tids.add(ident)
        if not isinstance(point, list) or len(point) != 3:
            return None
        leg, side, ticks = point
        if not (_plain_int(leg) and leg in (0, 1)):
            return None
        if not (_plain_int(side) and side in (0, 1)):
            return None
        if not (_plain_int(ticks) and lo <= ticks <= hi):
            return None
        if not (_plain_int(reported) or reported == "no_output"):
            return None
    return lo, hi


def _answer(programs, leg, side, ticks):
    point = {"leg": leg, "side": side, "ticks": ticks}
    for ident, tests, result in programs:
        if all(RELATIONS[relation](point[name], bound) for name, relation, bound in tests):
            return ident, _value(result, point)
    return 0, "no_output"


def _owed(leg, side, ticks):
    cents = TICK_CENTS[leg]
    return (ticks if side == 0 else 0 - ticks) * cents


def _label(leg, side, ticks, got, owed):
    if got == "no_output":
        return "no_output"
    sign = 1 if side == 0 else -1
    swapped = sign * ticks * TICK_CENTS[1 - leg]
    if ticks != 0 and got == swapped and swapped != owed:
        return "leg_rate_confusion"
    if ticks != 0 and got == ticks * TICK_CENTS[leg] and got != owed:
        return "sign_ignored"
    if owed != 0 and got == 0 - owed:
        return "sign_inversion"
    return "other_value"


def audit(packet):
    bounds = _admissible(packet)
    if bounds is None:
        return dict(BLANK)
    lo, hi = bounds
    programs = packet["clauses"]

    rejected = []
    blessed = 0
    known = set()
    for ident, point, reported in packet["tests"]:
        leg, side, ticks = point
        known.add((leg, side, ticks))
        clause, got = _answer(programs, leg, side, ticks)
        if got != reported:
            rejected.append((ident, point, got, clause))
        if reported != _owed(leg, side, ticks):
            blessed += 1
    rejected.sort(key=lambda entry: entry[0])

    wrong = []
    missing = []
    for leg in (0, 1):
        for side in (0, 1):
            for ticks in range(lo, hi + 1):
                clause, got = _answer(programs, leg, side, ticks)
                owed = _owed(leg, side, ticks)
                if (leg, side, ticks) not in known:
                    missing.append([leg, side, ticks])
                if got != owed:
                    wrong.append((leg, side, ticks, clause, got, owed))

    report = dict(BLANK)
    report["inconsistent_tests"] = [entry[0] for entry in rejected]
    report["tests_blessing_defect"] = blessed
    report["violating_inputs"] = len(wrong)
    report["untested_min"] = missing[0] if missing else []

    if rejected:
        ident, point, got, clause = rejected[0]
        report["status"] = "report_inconsistent"
        report["witness"] = list(point)
        report["witness_clause"] = clause
        report["observed"] = got
        report["expected"] = _owed(*point)
    elif wrong:
        leg, side, ticks, clause, got, owed = wrong[0]
        report["status"] = "defective"
        report["defect"] = _label(leg, side, ticks, got, owed)
        report["witness"] = [leg, side, ticks]
        report["witness_clause"] = clause
        report["observed"] = got
        report["expected"] = owed
    else:
        report["status"] = "conforming"
    return report
