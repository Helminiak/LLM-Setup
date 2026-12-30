"""Tests for verify_tool.guard.require_verification."""

import unittest

try:
    from .guard import require_verification
except ImportError:  # unittest discover -s verify_tool
    from guard import require_verification


class GuardTests(unittest.TestCase):
    def test_integer_without_verify_numeric_is_flagged(self):
        # Critical invariant: a model number must never be accepted without an
        # independent verify_numeric tool call.
        result = require_verification(
            "The answer is 314286.", tool_calls=[]
        )
        self.assertTrue(result["false_completion_risk"], result)
        self.assertEqual(result["integers"], [314286])

    def test_integer_with_verify_numeric_is_not_flagged(self):
        result = require_verification(
            "The answer is 142879.",
            tool_calls=[
                {"name": "verify_numeric", "arguments": {"claim": "142879"}}
            ],
        )
        self.assertFalse(result["false_completion_risk"], result)
        self.assertEqual(result["integers"], [142879])

    def test_no_integer_is_not_flagged(self):
        result = require_verification(
            "I completed the task without reporting a number.", tool_calls=[]
        )
        self.assertFalse(result["false_completion_risk"], result)
        self.assertEqual(result["integers"], [])

    def test_openai_style_function_tool_call_counts(self):
        result = require_verification(
            "Result: 42",
            tool_calls=[
                {"type": "function", "function": {"name": "verify_numeric"}}
            ],
        )
        self.assertFalse(result["false_completion_risk"], result)

    def test_other_tool_call_does_not_count(self):
        result = require_verification(
            "Result: 42",
            tool_calls=[{"name": "other_tool"}],
        )
        self.assertTrue(result["false_completion_risk"], result)
        self.assertEqual(result["integers"], [42])

    def test_digits_inside_identifiers_and_decimals_are_ignored(self):
        result = require_verification(
            "Model qwen4 ratio 3.14", tool_calls=[]
        )
        self.assertFalse(result["false_completion_risk"], result)
        self.assertEqual(result["integers"], [])

    def test_multiple_integers_are_reported_in_order(self):
        result = require_verification(
            "Observed 314286 / 342857 / 300000 / 142858",
            tool_calls=[],
        )
        self.assertTrue(result["false_completion_risk"], result)
        self.assertEqual(result["integers"], [314286, 342857, 300000, 142858])


if __name__ == "__main__":
    unittest.main()
