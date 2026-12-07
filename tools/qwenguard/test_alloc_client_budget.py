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

    def test_window_constrained_with_large_client_budget_clamps(self):
        r = allocate(20000, 19000, None, False, client_max_tokens=24576)
        self.assertTrue(r["ok"], r.get("detail"))
        self.assertLessEqual(r["max_tokens"], 1000)    # clamped to the window

    def test_no_client_budget_uses_window(self):
        r = allocate(131072, 1000, None, False)
        self.assertTrue(r["ok"])
        self.assertEqual(r["max_tokens"], 130072)

    def test_tool_reserve_bounded_by_client_budget(self):
        r = allocate(131072, 27, None, True, client_max_tokens=2048)
        self.assertTrue(r["ok"], r.get("detail"))
        self.assertEqual(r["reasoning_budget"] + r["answer_space"], r["max_tokens"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
