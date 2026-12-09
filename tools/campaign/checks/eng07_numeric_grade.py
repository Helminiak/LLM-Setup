#!/usr/bin/env python3
"""ENG07 exact statistics grader. Usage: eng07_numeric_grade.py WORKDIR.

Tests live here, independent of the retained selftest solutions. Candidate code
runs in an isolated Python subprocess with a 15-second wall limit. This is a
correctness grader, not a security sandbox for hostile Python.
"""
import decimal
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from fractions import Fraction

TASK = "ENG07"
MODULE = "eng07_candidate"
LIMIT = 15
KEYS = {"count", "total", "minimum", "maximum", "mean", "variance", "p50", "p95", "p99"}


def oracle(data, places):
    """Fraction + high precision Decimal oracle, independent of integer formatter.

    Fixture magnitudes are < 10**101 and lengths <= 201. Precision 800 keeps
    rational division error far below any rounding boundary in these fixtures.
    """
    ordered = sorted(data)
    n = len(data)
    total = sum(data)
    out = dict.fromkeys(KEYS)
    out.update(count=n, total=total)
    if not n:
        return out

    def formatted(value):
        with decimal.localcontext() as context:
            context.prec = 800
            converted = decimal.Decimal(value.numerator) / decimal.Decimal(value.denominator)
            rounded = converted.quantize(decimal.Decimal(1).scaleb(-places),
                                         rounding=decimal.ROUND_HALF_EVEN)
            if rounded == 0:
                rounded = abs(rounded)
            return f"{rounded:.{places}f}"

    mean = Fraction(total, n)
    variance = sum(((Fraction(x) - mean) ** 2 for x in data), Fraction()) / n
    out.update(minimum=ordered[0], maximum=ordered[-1], mean=formatted(mean),
               variance=formatted(variance))
    for percentile in (50, 95, 99):
        rank, remainder = divmod(percentile * n, 100)
        out[f"p{percentile}"] = ordered[rank + bool(remainder) - 1]
    return out


def exact_result(actual, expected):
    assert type(actual) is dict and set(actual) == KEYS
    assert actual == expected, (actual, expected)
    for key, value in expected.items():
        assert type(actual[key]) is type(value), key


def value_case(data, places=3, expected=None, generator=False):
    def check(module):
        original = list(data)
        argument = (x for x in data) if generator else data
        actual = module.summarize(argument, places)
        exact_result(actual, oracle(original, places) if expected is None else expected)
        assert data == original, "mutated input"
    return check


def raises_case(values, places, exception):
    def check(module):
        try:
            module.summarize(values, places)
        except exception:
            return
        raise AssertionError(f"expected {exception.__name__}")
    return check


def default_case(module):
    exact_result(module.summarize([1, 2]), oracle([1, 2], 3))


def cases():
    checks = [("default-places", default_case)]
    fixtures = [
        ("empty", [], 3), ("empty-zero-places", [], 0),
        ("empty-max-places", [], 9), ("singleton", [7], 3),
        ("negative-singleton", [-7], 9), ("zeros", [0] * 5, 0),
        ("constant", [19] * 9, 4), ("unsorted-duplicates", [7, -2, 7, 0, -2], 3),
        ("population-not-sample", [0, 2], 2),
        ("mean-even-tie", [0, 1], 0), ("mean-odd-tie", [1, 2], 0),
        ("negative-even-tie", [-1, 0], 0), ("negative-odd-tie", [-2, -1], 0),
        ("decimal-even-tie", [0] * 7 + [1], 2),
        ("decimal-odd-tie", [0] * 5 + [1] * 3, 2),
        ("negative-decimal-tie", [0] * 7 + [-1], 2),
        ("negative-decimal-odd-tie", [0] * 5 + [-1] * 3, 2),
        ("variance-even-tie", [0, 1], 1),
        ("variance-odd-tie", [0, 0, 0, 1], 3),
        ("thirds", [-1, 0, 0], 9), ("symmetric", [-3, -1, 1, 3], 5),
        ("rank-two", [2, 99], 3), ("rank-three", [8, -5, 77], 3),
        ("rank-19", list(range(19)), 0), ("rank-20", list(range(20)), 0),
        ("rank-21", list(range(21)), 0), ("rank-99", list(range(99)), 2),
        ("rank-100", list(range(100)), 2), ("rank-101", list(range(101)), 2),
        ("rank-200", list(range(200)), 2), ("rank-201", list(range(201)), 2),
        ("above-float-exactness", [2 ** 60, 2 ** 60 + 1], 3),
        ("cancellation", [10 ** 100 + k for k in (1, 2, 3)], 9),
        ("huge-signs", [-10 ** 100, 10 ** 100], 0),
        ("decimal-carry", [999, 1000], 0),
        ("mixed-fixed-data", [((i * 7919) % 233) - 116 for i in range(137)], 7),
    ]
    checks.extend((name, value_case(data, places)) for name, data, places in fixtures)
    checks.append(("generator", value_case([5, -3, 5, 11], 6, generator=True)))
    checks.append(("empty-generator", value_case([], 4, generator=True)))
    # A hand-calculated anchor guards the oracle and the result shape together.
    checks.append(("hand-calculated", value_case([0, 1], 2, dict(
        count=2, total=1, minimum=0, maximum=1, mean="0.50", variance="0.25",
        p50=0, p95=1, p99=1))))
    for name, values in [("bool", [True]), ("float", [1.0]),
                         ("string", ["1"]), ("none", [1, None])]:
        checks.append((f"reject-{name}", raises_case(values, 3, TypeError)))
    for name, places in [("negative", -1), ("too-large", 10), ("bool", True),
                         ("float", 2.0), ("string", "3"), ("none", None)]:
        checks.append((f"reject-places-{name}", raises_case([], places, ValueError)))
        # Non-empty input too: a candidate that validates `places` only on the empty path passed
        # every empty-input case (independent review, 2026-12-09, finding P1-3). The contract says
        # an invalid `places` raises for any input, so it is exercised with a real sample.
        checks.append((f"reject-places-{name}-nonempty", raises_case([1], places, ValueError)))
    return checks


EXPECTED = len(cases())


def worker(candidate, receipt):
    passed, failures = 0, []
    try:
        spec = importlib.util.spec_from_file_location(MODULE, candidate)
        module = importlib.util.module_from_spec(spec)
        sys.modules[MODULE] = module
        spec.loader.exec_module(module)
        for name, check in cases():
            try:
                check(module)
            except BaseException:
                failures.append(name)
            else:
                passed += 1
    except BaseException:
        failures.append("import")
    Path(receipt).write_text(json.dumps({"passed": passed, "total": EXPECTED,
                                        "failures": failures}), encoding="utf-8")
    return 0 if passed == EXPECTED and not failures else 1


def extract(raw):
    """Accept one fenced python block or an unfenced module; reject extra prose."""
    text = raw.strip()
    match = re.fullmatch(r"```(?:python|py)?[ \t]*\r?\n(.*?)\r?\n```", text, re.S)
    if match and "```" not in match.group(1):
        return match.group(1) + "\n"
    if "```" in text:
        raise ValueError("expected exactly one code block")
    return text + "\n"


def main():
    passed, reason = 0, "invalid-input"
    try:
        if len(sys.argv) != 2:
            raise ValueError("workdir required")
        workdir = Path(sys.argv[1]).resolve(strict=True)
        code = extract((workdir / "model_output.txt").read_text(encoding="utf-8"))
        candidate = workdir / f"{MODULE}.py"
        candidate.write_text(code, encoding="utf-8")
        with tempfile.TemporaryDirectory(prefix=f"{MODULE}-grade-") as temporary:
            receipt = Path(temporary) / "result.json"
            # stdout never determines a grade, including on import or early exit.
            child = subprocess.run(
                [sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                 "--worker", str(candidate), str(receipt)], cwd=workdir,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=LIMIT,
                env={**os.environ, "PYTHONHASHSEED": "0"})
            result = json.loads(receipt.read_text(encoding="utf-8"))
            score = result.get("passed")
            if (type(score) is not int or not 0 <= score <= EXPECTED
                    or result.get("total") != EXPECTED):
                raise ValueError("invalid receipt")
            passed = score
            if child.returncode == 0 and passed == EXPECTED and result["failures"] == []:
                print(f"{TASK} SCORE: {passed}/{EXPECTED} PASS")
                return 0
            # A full-looking receipt with a failed process is never a full score.
            passed = min(passed, EXPECTED - 1)
            reason = result["failures"][0] if result["failures"] else "worker-exit"
    except subprocess.TimeoutExpired:
        reason = "timeout"
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        pass
    print(f"{TASK} SCORE: {passed}/{EXPECTED} FAIL ({reason})")
    return 1


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--worker":
        sys.exit(worker(sys.argv[2], sys.argv[3]))
    sys.exit(main())
