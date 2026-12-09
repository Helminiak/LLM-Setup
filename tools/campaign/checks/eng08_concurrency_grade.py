#!/usr/bin/env python3
"""ENG08 ordering, idempotency and concurrent snapshot grader.

Usage: eng08_concurrency_grade.py WORKDIR. Inputs, barriers and expected results
are fixed. Concurrent checks accept every legal linearization; no assertion
requires a particular OS scheduling order or uses sleep-based race timing.
Candidate execution has a 15-second outer limit. This is not a security sandbox.
"""
import importlib.util
import _thread
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time

TASK = "ENG08"
MODULE = "eng08_candidate"
LIMIT = 15
KEYS = {"values", "total", "accepted"}
LOCK_TYPES = (_thread.LockType, type(threading.RLock()))


def oracle(events):
    # Recompute from the entire accepted history, rather than mirroring the
    # reference's incremental state transition.
    unique = {}
    for event in events:
        unique.setdefault(event[0], event)
    sources = {event[1] for event in unique.values()}
    values = {source: max((event for event in unique.values() if event[1] == source),
                          key=lambda event: (event[2], event[0]))[3]
              for source in sources}
    return {"values": values, "total": sum(values.values()), "accepted": len(unique)}


def shape(snapshot):
    assert type(snapshot) is dict and set(snapshot) == KEYS
    assert type(snapshot["values"]) is dict
    assert all(isinstance(key, str) and type(value) is int
               for key, value in snapshot["values"].items())
    assert type(snapshot["total"]) is int and type(snapshot["accepted"]) is int
    assert snapshot["accepted"] >= len(snapshot["values"])
    assert snapshot["total"] == sum(snapshot["values"].values())


def history_case(events):
    def check(module):
        aggregator = module.ConcurrentAggregator()
        history, seen, snapshots = [], set(), []
        shape(aggregator.snapshot())
        assert aggregator.snapshot() == oracle([])
        for event in events:
            answer = aggregator.add(*event)
            assert type(answer) is bool and answer == (event[0] not in seen)
            seen.add(event[0])
            history.append(event)
            actual = aggregator.snapshot()
            shape(actual)
            assert actual == oracle(history)
            snapshots.append((actual, oracle(history)))
        for actual, expected in snapshots:
            assert actual == expected, "old snapshot changed"
    return check


def snapshot_isolation(module):
    aggregator = module.ConcurrentAggregator()
    aggregator.add("id", "a", 1, 7)
    snapshot = aggregator.snapshot()
    snapshot["values"]["a"] = 999
    snapshot["values"]["injected"] = -1
    snapshot["accepted"] = -1
    snapshot["total"] = -1
    assert aggregator.snapshot() == oracle([("id", "a", 1, 7)])


def independent_instances(module):
    one, two = module.ConcurrentAggregator(), module.ConcurrentAggregator()
    assert one.add("id", "source", 0, 8) is True
    assert two.snapshot() == oracle([])
    assert two.add("id", "source", 0, -8) is True
    assert one.snapshot() == oracle([("id", "source", 0, 8)])
    assert two.snapshot() == oracle([("id", "source", 0, -8)])


def duplicate_interleavings(module):
    """Try a duplicate at each Python-line boundary of the first add.

    The first caller is explicitly parked. The second runs until it returns or
    attempts a native Lock/RLock held by the first, then the first is released.
    C-call profiling observes lock ownership without replacing candidate locks
    or inspecting private attributes. Thus a check-before-lock implementation
    cannot evade the test just because the GIL happened to serialize a stress
    run. Timeouts detect missing progress; they never choose the interleaving.
    """
    filename = module.__file__
    event = ("duplicate", "shared", 0, 5)
    baseline = module.ConcurrentAggregator()
    lines = []

    def count(frame, kind, argument):
        if kind == "line" and frame.f_code.co_filename == filename:
            lines.append(frame.f_lineno)
        return count

    sys.settrace(count)
    try:
        assert baseline.add(*event) is True
    finally:
        sys.settrace(None)

    for boundary in range(min(len(lines), 128)):
        aggregator = module.ConcurrentAggregator()
        messages = queue.Queue()
        resume = threading.Event()
        held, frozen = set(), set()
        answers, errors = [None, None], [None, None]

        def first():
            index = 0

            def profile(frame, kind, function):
                owner = getattr(function, "__self__", None)
                name = getattr(function, "__name__", "")
                if not isinstance(owner, LOCK_TYPES):
                    return
                if kind == "c_return" and name in ("acquire", "__enter__"):
                    held.add(id(owner))
                elif kind == "c_return" and name in ("release", "__exit__"):
                    # A recursive release may leave an RLock held by this thread.
                    owned = owner._is_owned() if hasattr(owner, "_is_owned") else owner.locked()
                    if not owned:
                        held.discard(id(owner))

            def trace(frame, kind, argument):
                nonlocal index
                if kind == "line" and frame.f_code.co_filename == filename:
                    if index == boundary:
                        frozen.update(held)
                        messages.put("paused")
                        if not resume.wait(3):
                            raise AssertionError("coordinator timeout")
                    index += 1
                return trace

            sys.setprofile(profile)
            sys.settrace(trace)
            try:
                answers[0] = aggregator.add(*event)
            except BaseException as error:
                errors[0] = type(error).__name__
            finally:
                sys.settrace(None)
                sys.setprofile(None)
                messages.put("first-done")

        def second():
            def profile(frame, kind, function):
                if (kind == "c_call" and getattr(function, "__name__", "")
                        in ("acquire", "__enter__")
                        and id(getattr(function, "__self__", None)) in frozen):
                    messages.put("contended")

            sys.setprofile(profile)
            try:
                answers[1] = aggregator.add(*event)
            except BaseException as error:
                errors[1] = type(error).__name__
            finally:
                sys.setprofile(None)
                messages.put("second-done")

        one = threading.Thread(target=first, daemon=True)
        two = threading.Thread(target=second, daemon=True)
        one.start()
        try:
            assert messages.get(timeout=3) == "paused"
            two.start()
            assert messages.get(timeout=3) in ("second-done", "contended")
        finally:
            resume.set()
        deadline = time.monotonic() + 3
        one.join(max(0, deadline - time.monotonic()))
        two.join(max(0, deadline - time.monotonic()))
        assert not one.is_alive() and not two.is_alive(), "thread timeout"
        assert not any(errors), errors
        assert all(type(answer) is bool for answer in answers)
        assert answers.count(True) == 1, (boundary, answers)
        assert aggregator.snapshot() == oracle([event])


def parallel_case(groups):
    """Barrier-coordinated API callers, including snapshots during writes.

    Duplicate IDs in these workloads always have identical payloads, so the
    final oracle is independent of which thread wins an overlapping add.
    """
    def check(module):
        aggregator = module.ConcurrentAggregator()
        barrier = threading.Barrier(len(groups))
        results = [[] for _ in groups]
        snapshots = [[] for _ in groups]
        errors = [None for _ in groups]

        def run(index):
            try:
                barrier.wait(timeout=3)
                for event in groups[index]:
                    answer = aggregator.add(*event)
                    assert type(answer) is bool
                    results[index].append(answer)
                    snapshot = aggregator.snapshot()
                    shape(snapshot)
                    # Keep the candidate's returned objects to detect aliasing.
                    snapshots[index].append((snapshot, {
                        "values": dict(snapshot["values"]), "total": snapshot["total"],
                        "accepted": snapshot["accepted"]}))
            except BaseException as error:
                errors[index] = type(error).__name__

        threads = [threading.Thread(target=run, args=(index,), daemon=True)
                   for index in range(len(groups))]
        for thread in threads:
            thread.start()
        deadline = time.monotonic() + 4
        for thread in threads:
            thread.join(max(0, deadline - time.monotonic()))
        assert not any(thread.is_alive() for thread in threads), "thread timeout"
        assert not any(errors), errors
        events = [event for group in groups for event in group]
        expected = oracle(events)
        assert sum(map(sum, results)) == expected["accepted"]
        final = aggregator.snapshot()
        shape(final)
        assert final == expected
        for group in snapshots:
            for actual, saved in group:
                assert actual == saved, "old concurrent snapshot changed"
                assert actual["accepted"] <= expected["accepted"]
    return check


def cases():
    histories = [
        ("empty", []),
        ("first", [("a", "x", 0, 5)]),
        ("zero", [("a", "x", 0, 0)]),
        ("negative", [("a", "x", 0, -9)]),
        ("replacement-not-addition", [("a", "x", 1, 8), ("b", "x", 2, 3)]),
        ("stale-counted", [("a", "x", 9, 8), ("b", "x", 1, 100)]),
        ("tie-descending", [("z", "x", 1, 9), ("a", "x", 1, 100)]),
        ("tie-ascending", [("a", "x", 1, 100), ("z", "x", 1, 9)]),
        ("sequence-before-id", [("z", "x", 1, 100), ("a", "x", 2, -3)]),
        ("sequence-numeric", [("a", "x", 10, 10), ("z", "x", 2, 2)]),
        ("id-lexical", [("9", "x", 4, 9), ("10", "x", 4, 10)]),
        ("duplicate", [("a", "x", 1, 7)] * 4),
        ("duplicate-newer-payload-ignored", [("a", "x", 1, 7), ("a", "x", 99, 100)]),
        ("duplicate-other-source-ignored", [("a", "x", 1, 7), ("a", "y", 99, 100)]),
        ("duplicate-stale-id-ignored", [("a", "x", 8, 7), ("b", "x", 1, 3),
                                        ("b", "y", 90, 200)]),
        ("sources-independent", [("a", "x", 90, 7), ("b", "y", 0, -7)]),
        ("zero-is-live-contribution", [("a", "x", 1, 7), ("b", "x", 2, 0)]),
        ("negative-replacement", [("a", "x", 1, 7), ("b", "x", 2, -8)]),
        ("unbounded-integers", [("a", "x", 10 ** 70, 10 ** 90),
                                ("z", "x", 10 ** 70 - 1, -10 ** 100)]),
        ("unicode-rank", [("é", "計", 1, 9), ("z", "計", 1, 3)]),
        ("case-sensitive-ids", [("a", "x", 1, 9), ("A", "x", 1, 3)]),
    ]
    checks = [(name, history_case(events)) for name, events in histories]
    permutation_events = [("d", "x", 3, 8), ("c", "y", 1, -5),
                          ("b", "x", 3, 1), ("a", "y", 7, 2)]
    for index, order in enumerate(((0, 1, 2, 3), (3, 2, 1, 0), (2, 0, 3, 1))):
        checks.append((f"arrival-permutation-{index}",
                       history_case([permutation_events[i] for i in order])))
    checks.extend([("snapshot-isolation", snapshot_isolation),
                   ("independent-instances", independent_instances),
                   ("duplicate-interleavings", duplicate_interleavings)])
    for workers in (2, 4, 8):
        independent = [[(f"e-{i}-{j}", f"s-{i}", j, j - 10)
                        for j in reversed(range(24))] for i in range(workers)]
        checks.append((f"parallel-independent-{workers}", parallel_case(independent)))
        shared = [(f"e-{j:03}", "same", j // 3, j - 30) for j in range(48)]
        groups = [shared[i:] + shared[:i] if i % 2 else list(reversed(shared))
                  for i in range(workers)]
        checks.append((f"parallel-retries-{workers}", parallel_case(groups)))
    # Every caller has a distinct ID but competes to update the same source.
    for workers in (4, 8):
        groups = [[(f"e-{i}-{j:02}", "shared", j, i * 100 - j)
                   for j in reversed(range(18))] for i in range(workers)]
        checks.append((f"parallel-shared-source-{workers}", parallel_case(groups)))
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
