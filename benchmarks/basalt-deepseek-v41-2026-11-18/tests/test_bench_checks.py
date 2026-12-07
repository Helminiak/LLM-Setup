"""Offline tests for bench/bench_basalt.py correctness checks. No network, no inference.

Importing the module performs no network or host calls; only check functions are exercised.
"""
import importlib.util, json, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("bench_basalt", str(ROOT / "bench" / "bench_basalt.py"))
bb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bb)
FX = {f["id"]: f for f in bb.FIXTURES}

GOOD_CODE = """def merge_intervals(intervals):
    if not intervals:
        return []
    intervals = sorted(intervals, key=lambda x: x[0])
    merged = [list(intervals[0])]
    for start, end in intervals[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged
"""


class Structured(unittest.TestCase):
    def ok(self, t):
        return bb.check_structured(t)[0]

    def test_exact_passes(self):
        self.assertTrue(self.ok('{"name":"nginx","ports":[80,443],"enabled":true}'))
        self.assertTrue(self.ok('```json\n{"name": "nginx", "ports": [80, 443], "enabled": true}\n```'))
        self.assertTrue(self.ok('  {"enabled": true, "ports": [443, 80], "name": "nginx"}\n'))

    def test_wrong_types_and_prose_fail(self):
        self.assertFalse(self.ok('Sure! {"name": 5, "ports": "80", "enabled": "yes"} hope that helps'))
        self.assertFalse(self.ok('Here it is: {"name":"nginx","ports":[80,443],"enabled":true}'))
        self.assertFalse(self.ok('{"name":"nginx","ports":[80,443],"enabled":"true"}'))
        self.assertFalse(self.ok('{"name":"nginx","ports":["80","443"],"enabled":true}'))
        self.assertFalse(self.ok('{"name":"nginx","ports":[80,443],"enabled":1}'))
        self.assertFalse(self.ok('{"name":"nginx","ports":[true,443],"enabled":true}'))
        self.assertFalse(self.ok('{"name":"apache","ports":[80,443],"enabled":true}'))
        self.assertFalse(self.ok('{"name":"nginx","ports":[80],"enabled":true}'))
        self.assertFalse(self.ok('{"name":"nginx","ports":[80,443,8080],"enabled":true}'))
        self.assertFalse(self.ok('{"name":"nginx","ports":[80,443],"enabled":true,"x":1}'))
        self.assertFalse(self.ok('{"name":"nginx","ports":[80,443]}'))
        self.assertFalse(self.ok('{"name":"nginx","ports":[80,443],"enabled":false}'))
        self.assertFalse(self.ok('[{"name":"nginx","ports":[80,443],"enabled":true}]'))
        self.assertFalse(self.ok(''))


class Reasoning(unittest.TestCase):
    def ok(self, t):
        return bb.check_reasoning(t)[0]

    def test_correct_forms_pass(self):
        self.assertTrue(self.ok("12:00 — the second train closes the 60 km head start at a relative speed of "
                                "\\(90-60=30\\) km/h, taking 2 hours after 10:00."))
        self.assertTrue(self.ok("**12:00 noon.** By 10:00 the first train is 60 km ahead; closing at 30 km/h takes 2 h."))
        self.assertTrue(self.ok("At 12:00 PM. The gap of 60 km closes at 30 km/h in 2 hours."))
        self.assertTrue(self.ok("Noon. Gap 60 km / 30 km/h = 2 h after 10:00."))

    def test_denial_and_wrong_fail(self):
        self.assertFalse(self.ok("It is not 12:00; the second train catches up at 13:00."))
        self.assertFalse(self.ok("12:00 is wrong. It catches up at 13:00."))
        self.assertFalse(self.ok("It never catches up at 12:00."))
        self.assertFalse(self.ok("11:00. The gap closes quickly."))
        self.assertFalse(self.ok("13:00 — not 12:00."))
        self.assertFalse(self.ok("12:00 AM."))
        self.assertFalse(self.ok("Midnight."))
        self.assertFalse(self.ok("At 12:00, or possibly 14:00."))
        self.assertFalse(self.ok("Two hours after the second departs."))
        self.assertFalse(self.ok(""))


class Coding(unittest.TestCase):
    def ok(self, t):
        return bb.check_coding(t)

    def test_correct_passes(self):
        r = self.ok(GOOD_CODE)
        self.assertTrue(r[0], r[1])
        self.assertTrue(self.ok("```python\n" + GOOD_CODE + "```")[0])

    def test_typing_import_and_annotations_pass(self):
        code = "from typing import List\n\n" + GOOD_CODE.replace(
            "def merge_intervals(intervals):", "def merge_intervals(intervals: List[List[int]]) -> List[List[int]]:")
        r = self.ok(code)
        self.assertTrue(r[0], r[1])

    def test_always_empty_fails(self):
        self.assertFalse(self.ok("def merge_intervals(intervals):\n    return []")[0])

    def test_unsorted_or_open_interval_semantics_fail(self):
        no_sort = GOOD_CODE.replace("sorted(intervals, key=lambda x: x[0])", "list(intervals)")
        self.assertFalse(self.ok(no_sort)[0])
        open_iv = GOOD_CODE.replace("start <= merged[-1][1]", "start < merged[-1][1]")
        self.assertFalse(self.ok(open_iv)[0])
        no_max = GOOD_CODE.replace("max(merged[-1][1], end)", "end")
        self.assertFalse(self.ok(no_max)[0])

    def test_truncated_code_fails(self):
        self.assertFalse(self.ok(GOOD_CODE[:160])[0])

    def test_unsafe_code_not_executed(self):
        for code in [
            "import os\ndef merge_intervals(i):\n    return []",
            "def merge_intervals(i):\n    open('/tmp/x','w')\n    return []",
            "def merge_intervals(i):\n    return ().__class__.__bases__",
            "def merge_intervals(i):\n    return eval('1')",
            "def merge_intervals(i):\n    return __import__('os')",
            "x = print('side effect')\ndef merge_intervals(i):\n    return []",
            "@decorate\ndef merge_intervals(i):\n    return []",
            "def merge_intervals(i):\n    return getattr(i, 'x')",
            "def merge_intervals(i):\n    return f'{i}'",
            "def merge_intervals(i):\n    with x:\n        pass",
            "def merge_intervals(i):\n    try:\n        pass\n    except Exception:\n        pass",
        ]:
            ok, detail = self.ok(code)
            self.assertFalse(ok, code)
            self.assertIn("not executed", detail, code)

    def test_resource_bound(self):
        loop = "def merge_intervals(i):\n    while True:\n        pass\n"
        ok, detail = self.ok(loop)
        self.assertFalse(ok)
        mem = "def merge_intervals(i):\n    x = [0] * (10 ** 10)\n    return []\n"
        self.assertFalse(self.ok(mem)[0])

    def test_wrong_return_shape_fails(self):
        self.assertFalse(self.ok("def merge_intervals(i):\n    return 5")[0])
        self.assertFalse(self.ok("def merge_intervals(i):\n    return None")[0])

    def test_two_code_blocks_ambiguous(self):
        t = "```python\n" + GOOD_CODE + "```\n```python\n" + GOOD_CODE + "```"
        self.assertFalse(self.ok(t)[0])


class FinishReasonAndRecord(unittest.TestCase):
    def test_length_finish_fails_even_if_content_good(self):
        self.assertFalse(bb.evaluate(FX["structured"], '{"name":"nginx","ports":[80,443],"enabled":true}', "length")[0])
        self.assertFalse(bb.evaluate(FX["coding"], GOOD_CODE, None)[0])
        self.assertTrue(bb.evaluate(FX["coding"], GOOD_CODE, "stop")[0])

    def test_run_record_stores_full_response_and_finish(self):
        long_text = GOOD_CODE + "\n" * 300
        raw = {"choices": [{"message": {"content": long_text}, "finish_reason": "stop"}],
               "usage": {"prompt_tokens": 56, "completion_tokens": 150},
               "timings": {"prompt_per_second": 600.0, "predicted_per_second": 31.0, "draft_n": 20}}
        rec = bb.run_record(0, FX["coding"], raw, 5.0)
        self.assertEqual(rec["response_text"], long_text)
        self.assertEqual(rec["finish_reason"], "stop")
        self.assertTrue(rec["correct"], rec["check_detail"])
        self.assertEqual(rec["timings"], raw["timings"])
        self.assertNotIn("output_head", rec)
        json.dumps(rec)

    def test_intended_config_is_labelled_not_effective(self):
        cfg = bb.intended_config(str(ROOT / "config" / "basalt_config.candidateB-spec3.json"))
        self.assertEqual(len(cfg["sha256"]), 64)
        self.assertIn("not proof of effective", cfg["note"])


class HistoricalPreserved(unittest.TestCase):
    """Historical JSON stays as recorded; it lacks the data needed to verify coding correctness."""

    def test_historical_runs_lack_full_output_and_finish_reason(self):
        for name in ("candidateA-baseline", "candidateB-spec3", "candidateC-ram6144"):
            d = json.loads((ROOT / "results" / (name + ".json")).read_text())
            self.assertEqual(len(d["runs"]), 9)
            for r in d["runs"]:
                self.assertTrue(r["correct"])  # recorded predicate pass, unchanged
                self.assertNotIn("finish_reason", r)
                self.assertLessEqual(len(r["output_head"]), 160)
                if r["fixture"] == "coding":
                    self.assertEqual(r["completion_tokens"], 200)  # hit the 200-token cap


if __name__ == "__main__":
    unittest.main()
