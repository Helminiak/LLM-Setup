import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from alloc import allocate


class TestClientBudgetNotRejected(unittest.TestCase):
    """Regression: a caller-supplied budget below the answer reserve must be honoured,
    not rejected. Before the fix, max_tokens=2048 with 131k of context free returned
    ok=False because reserve(8192) was compared against the client's budget."""

    def test_small_client_budget_with_ample_context_is_accepted(self):
        r = allocate(131072, 27, None, False, client_max_tokens=2048)
        self.assertTrue(r["ok"], r.get("detail"))
        self.assertEqual(r["max_tokens"], 2048)          # honoured, never raised
        self.assertGreaterEqual(r["reasoning_budget"], 256)
        self.assertGreaterEqual(r["answer_space"], 1024)  # reply not starved
        self.assertEqual(r["reasoning_budget"] + r["answer_space"], r["max_tokens"])

    def test_client_budget_never_raised(self):
        r = allocate(131072, 27, None, False, client_max_tokens=4096)
        self.assertEqual(r["max_tokens"], 4096)

    def test_absurdly_small_budget_still_rejected(self):
        r = allocate(131072, 27, None, False, client_max_tokens=16)
        self.assertFalse(r["ok"])       # cannot hold 256 reasoning + an answer

    def test_window_constrained_without_client_budget_unchanged(self):
        r = allocate(1000, 950, None, False)           # 50 left, reserve 8192
        self.assertFalse(r["ok"])
        self.assertIn("insufficient context", r["detail"])

    def test_window_constrained_verdict_is_cap_independent(self):
        a = allocate(20000, 19000, None, False)
        b = allocate(20000, 19000, None, False, client_max_tokens=24576)
        self.assertEqual(a["ok"], b["ok"])

    def test_no_client_budget_uses_window(self):
        r = allocate(131072, 1000, None, False)
        self.assertTrue(r["ok"])
        self.assertEqual(r["max_tokens"], 130072)

    def test_tool_reserve_bounded_by_client_budget(self):
        r = allocate(131072, 27, None, True, client_max_tokens=2048)
        self.assertTrue(r["ok"], r.get("detail"))
        self.assertEqual(r["reasoning_budget"] + r["answer_space"], r["max_tokens"])


class TestCodexReview20261207(unittest.TestCase):
    """Regression tests for the three findings in the independent review of fe9a6b9.

    Each case was demonstrated by the reviewer with an executable probe.
    """

    def test_verdict_does_not_depend_on_whether_a_client_cap_is_present(self):
        # The original defect was the ASYMMETRY: the same window state produced different
        # verdicts depending on whether the caller passed a cap. The uniform rule makes that
        # impossible - a large cap can neither create nor destroy a pass.
        without = allocate(20000, 19000, None, False)
        with_cap = allocate(20000, 19000, None, False, client_max_tokens=24576)
        self.assertEqual(without["ok"], with_cap["ok"],
                         "verdict must not depend on the presence of a client cap")
        # And a genuinely unusable window is still refused for both.
        tiny = allocate(20000, 19750, None, False)          # 250 left < MIN_ANSWER
        tiny_cap = allocate(20000, 19750, None, False, client_max_tokens=2048)
        self.assertFalse(tiny["ok"])
        self.assertFalse(tiny_cap["ok"])

    def test_no_allocation_with_empty_answer_space(self):
        # Reasoning must never consume the entire budget: a "successful" allocation that cannot
        # emit a reply is a failure (would surface as finish_reason=length with empty content).
        r = allocate(131072, 27, None, False, client_max_tokens=256)
        self.assertFalse(r["ok"])
        self.assertIn("no answer space", r.get("detail", ""))

    def test_answer_space_floor_respected_when_accepted(self):
        r = allocate(131072, 27, None, False, client_max_tokens=2048)
        self.assertTrue(r["ok"], r.get("detail"))
        self.assertGreaterEqual(r["answer_space"], 512)

    def test_zero_and_negative_client_caps_are_rejected_not_ignored(self):
        for bad in (0, -1, -2048, True, "2048", 1.5):
            r = allocate(131072, 27, None, False, client_max_tokens=bad)
            self.assertFalse(r["ok"], f"client_max_tokens={bad!r} must be rejected")
            self.assertIn("invalid client max_tokens", r.get("detail", ""))

    def test_client_cap_is_never_raised(self):
        for cap in (2048, 4096, 8192, 16384):
            r = allocate(131072, 27, None, False, client_max_tokens=cap)
            self.assertTrue(r["ok"], r.get("detail"))
            self.assertLessEqual(r["max_tokens"], cap)


if __name__ == "__main__":
    unittest.main(verbosity=1)
