"""Tests for verify_tool.numeric.verify."""

import unittest

try:
    from .numeric import verify
except ImportError:  # unittest discover -s verify_tool
    from numeric import verify


class VerifyNumericTests(unittest.TestCase):
    def test_correct_claim(self):
        result = verify("142879", "(120000 + 22879)")
        self.assertEqual(
            result,
            {
                "ok": True,
                "computed": 142879,
                "claimed": 142879,
                "reason": "claim matches independently computed value",
            },
        )

    def test_wrong_claim(self):
        result = verify("314286", "142879")
        self.assertFalse(result["ok"])
        self.assertEqual(result["computed"], 142879)
        self.assertEqual(result["claimed"], 314286)
        self.assertIn("does not match", result["reason"])

    def test_multi_step_expression_with_precedence(self):
        result = verify("142879", "17 * 8405 - (6 + 0)")  # 142885 - 6
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["computed"], 142879)

    def test_division_exact(self):
        result = verify("42", "84 / 2")
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["computed"], 42)

    def test_division_non_integer_is_rejected(self):
        result = verify("1", "3 / 2")
        self.assertFalse(result["ok"])
        self.assertIsNone(result["computed"])

    def test_modulo(self):
        result = verify("3", "17 % 7")
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["computed"], 3)

    def test_exponent(self):
        result = verify("1024", "2 ** 10")
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["computed"], 1024)

    def test_negative_integer_claim_and_expression(self):
        result = verify("-5", "10 - 15")
        self.assertTrue(result["ok"], result)

    def test_large_exact_integer(self):
        result = verify(
            "123456789012345678900000000000",
            "12345678901234567890 * 10000000000",
        )
        self.assertTrue(result["ok"], result)

    def test_rejects_dunder_import(self):
        result = verify("0", "__import__('os').system('echo hi')")
        self.assertFalse(result["ok"])
        self.assertIsNone(result["computed"])
        self.assertIn("rejected expression", result["reason"])

    def test_rejects_attribute_access(self):
        result = verify("0", "(1).real")
        self.assertFalse(result["ok"])
        self.assertIn("Attribute", result["reason"])

    def test_rejects_name(self):
        result = verify("0", "x + 1")
        self.assertFalse(result["ok"])
        self.assertIn("Name", result["reason"])

    def test_rejects_float_constant(self):
        result = verify("1", "1.0 + 0")
        self.assertFalse(result["ok"])
        self.assertIn("integer constants", result["reason"])

    def test_rejects_call_even_with_allowed_name_shape(self):
        result = verify("0", "int('5')")
        self.assertFalse(result["ok"])
        self.assertIn("Call", result["reason"])

    def test_non_integer_claim(self):
        result = verify("about 142879", "142879")
        self.assertFalse(result["ok"])
        self.assertIsNone(result["claimed"])
        self.assertEqual(result["computed"], 142879)
        self.assertIn("not an integer", result["reason"])

    def test_decimal_claim_is_not_an_integer(self):
        result = verify("142879.0", "142879")
        self.assertFalse(result["ok"])
        self.assertIsNone(result["claimed"])

    def test_empty_claim(self):
        result = verify("", "142879")
        self.assertFalse(result["ok"])
        self.assertIsNone(result["claimed"])

    def test_division_by_zero_rejected(self):
        result = verify("0", "1 / 0")
        self.assertFalse(result["ok"])
        self.assertIsNone(result["computed"])
        self.assertIn("division by zero", result["reason"])

    def test_negative_exponent_rejected(self):
        result = verify("0", "2 ** -1")
        self.assertFalse(result["ok"])
        self.assertIn("negative exponent", result["reason"])

    def test_syntax_error_rejected(self):
        result = verify("0", "1 +")
        self.assertFalse(result["ok"])
        self.assertIn("rejected expression", result["reason"])

    def test_verify_does_not_use_eval(self):
        # An expression that would run code if eval() were used must be rejected.
        result = verify("1", "[x for x in range(1)]")
        self.assertFalse(result["ok"])
        self.assertIn("ListComp", result["reason"])

    def test_malformed_claim_is_not_accepted_even_when_value_matches(self):
        # Regression guard: accepting a non-integer claim string would weaken
        # the verification contract.
        result = verify("142,879", "142879")
        self.assertFalse(result["ok"])
        self.assertIsNone(result["claimed"])


if __name__ == "__main__":
    unittest.main()
