# violates: test_report_verification
RATE = (1250, 250)  # cents per tick: index 0 outright, index 1 calendar spread
VARS = ("leg", "side", "ticks")
OPS = ("==", "!=", "<", "<=", ">", ">=")
LIMIT = 10000
EMPTY = {"status": "invalid", "defect": "none", "witness": [], "witness_clause": 0,
         "observed": 0, "expected": 0, "inconsistent_tests": [],
         "tests_blessing_defect": 0, "violating_inputs": 0, "untested_min": []}


def _int(x):
    return type(x) is int


def _ok_expr(e):
    if type(e) is not list or not e or type(e[0]) is not str:
        return False
    head = e[0]
    if head == "k":
        return len(e) == 2 and _int(e[1])
    if head == "v":
        return len(e) == 2 and e[1] in VARS
    if head == "neg":
        return len(e) == 2 and _ok_expr(e[1])
    if head in ("add", "mul"):
        return len(e) == 3 and _ok_expr(e[1]) and _ok_expr(e[2])
    return False


def _ev(e, env):
    head = e[0]
    if head == "k":
        return e[1]
    if head == "v":
        return env[e[1]]
    if head == "neg":
        return -_ev(e[1], env)
    if head == "add":
        return _ev(e[1], env) + _ev(e[2], env)
    return _ev(e[1], env) * _ev(e[2], env)


def _holds(cond, env):
    var, op, val = cond
    x = env[var]
    if op == "==":
        return x == val
    if op == "!=":
        return x != val
    if op == "<":
        return x < val
    if op == "<=":
        return x <= val
    if op == ">":
        return x > val
    return x >= val


def _packet_ok(packet):
    if type(packet) is not dict or set(packet) != {"domain", "clauses", "tests"}:
        return False
    dom = packet["domain"]
    if type(dom) is not dict or set(dom) != {"ticks_lo", "ticks_hi"}:
        return False
    lo, hi = dom["ticks_lo"], dom["ticks_hi"]
    if not (_int(lo) and _int(hi)):
        return False
    if not (-LIMIT <= lo <= hi <= LIMIT):
        return False
    clauses = packet["clauses"]
    if type(clauses) is not list or not clauses:
        return False
    seen = set()
    for clause in clauses:
        if type(clause) is not list or len(clause) != 3:
            return False
        cid, guard, expr = clause
        if not _int(cid) or cid <= 0 or cid in seen:
            return False
        seen.add(cid)
        if type(guard) is not list:
            return False
        for cond in guard:
            if type(cond) is not list or len(cond) != 3:
                return False
            var, op, val = cond
            if var not in VARS or op not in OPS or not _int(val):
                return False
        if not _ok_expr(expr):
            return False
    tests = packet["tests"]
    if type(tests) is not list:
        return False
    seen_t = set()
    for test in tests:
        if type(test) is not list or len(test) != 3:
            return False
        tid, inp, reported = test
        if not _int(tid) or tid <= 0 or tid in seen_t:
            return False
        seen_t.add(tid)
        if type(inp) is not list or len(inp) != 3:
            return False
        leg, side, ticks = inp
        if not (_int(leg) and leg in (0, 1)):
            return False
        if not (_int(side) and side in (0, 1)):
            return False
        if not (_int(ticks) and lo <= ticks <= hi):
            return False
        if not (_int(reported) or reported == "no_output"):
            return False
    return True


def _required(leg, side, ticks):
    rate = RATE[leg]
    signed = ticks if side == 0 else -ticks
    return signed * rate


def _run(clauses, leg, side, ticks):
    env = {"leg": leg, "side": side, "ticks": ticks}
    for cid, guard, expr in clauses:
        good = True
        for cond in guard:
            if not _holds(cond, env):
                good = False
                break
        if good:
            return cid, _ev(expr, env)
    return 0, "no_output"


def _classify(leg, side, ticks, observed, expected):
    if observed == "no_output":
        return "no_output"
    rate = RATE[leg]
    other = RATE[1 - leg]
    sign = 1 if side == 0 else -1
    alt = sign * ticks * other
    if ticks != 0 and observed == alt and alt != expected:
        return "leg_rate_confusion"
    if ticks != 0 and observed == ticks * rate and observed != expected:
        return "sign_ignored"
    if expected != 0 and observed == -expected:
        return "sign_inversion"
    return "other_value"


def audit(packet):
    if not _packet_ok(packet):
        return dict(EMPTY)
    lo = packet["domain"]["ticks_lo"]
    hi = packet["domain"]["ticks_hi"]
    clauses = packet["clauses"]
    tests = packet["tests"]

    collapsed = {}
    for _tid, _inp, _reported in tests:
        collapsed[tuple(_inp)] = [_tid, _inp, _reported]
    tests = list(collapsed.values())
    verified = []
    blessed = 0
    tested_inputs = set()
    for tid, inp, reported in sorted(tests, key=lambda row: row[0]):
        leg, side, ticks = inp
        tested_inputs.add((leg, side, ticks))
        cid, actual = _run(clauses, leg, side, ticks)
        if actual != reported:
            verified.append([tid, inp, actual, cid])
        if reported != _required(leg, side, ticks):
            blessed += 1

    violations = []
    for leg in (0, 1):
        for side in (0, 1):
            for ticks in range(lo, hi + 1):
                cid, actual = _run(clauses, leg, side, ticks)
                want = _required(leg, side, ticks)
                if actual != want:
                    violations.append((leg, side, ticks, cid, actual, want))

    untested = []
    for leg in (0, 1):
        for side in (0, 1):
            for ticks in range(lo, hi + 1):
                if (leg, side, ticks) not in tested_inputs:
                    untested = [leg, side, ticks]
                    break
            if untested:
                break
        if untested:
            break

    out = dict(EMPTY)
    out["inconsistent_tests"] = sorted(row[0] for row in verified)
    out["tests_blessing_defect"] = blessed
    out["violating_inputs"] = len(violations)
    out["untested_min"] = untested

    if verified:
        tid, inp, actual, cid = verified[0]
        out["status"] = "report_inconsistent"
        out["witness"] = list(inp)
        out["witness_clause"] = cid
        out["observed"] = actual
        out["expected"] = _required(*inp)
        return out
    if violations:
        leg, side, ticks, cid, actual, want = violations[0]
        out["status"] = "defective"
        out["defect"] = _classify(leg, side, ticks, actual, want)
        out["witness"] = [leg, side, ticks]
        out["witness_clause"] = cid
        out["observed"] = actual
        out["expected"] = want
        return out
    out["status"] = "conforming"
    return out
