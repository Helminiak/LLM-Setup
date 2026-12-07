"""Regressions for the defects found in the 2026-12-07 independent (Codex) review.

Each test here corresponds to a specific finding. They exist because the previous suite did not
constrain the implementation on these points — a broken build passed it.

Findings covered:
  B1  empty `content: []` was counted as one character of output, so a blank turn read as complete
  B2  a later choice ending in `length` was ignored because only choices[0] was inspected
  B3  a refusal delivered via `message.refusal` with null content was marked empty_final_content
  B4  treating the multimodal list form via len(list) rather than summing text parts
"""
import unittest

import qwenguard as qg


def scan(choices, ct=None):
    return qg._scan_json({"choices": choices, "usage": {"completion_tokens": ct} if ct else {}})


class TestContentLength(unittest.TestCase):
    def test_empty_list_is_zero_content(self):
        self.assertEqual(qg._content_len([]), 0)

    def test_list_of_empty_text_parts_is_zero(self):
        self.assertEqual(qg._content_len([{"type": "text", "text": ""}]), 0)

    def test_list_sums_text_parts(self):
        self.assertEqual(qg._content_len([{"text": "abc"}, {"text": "de"}]), 5)

    def test_string_len(self):
        self.assertEqual(qg._content_len("hello"), 5)

    def test_none_is_zero(self):
        self.assertEqual(qg._content_len(None), 0)


class TestEmptyArrayNotComplete(unittest.TestCase):
    """B1 — the exact case the old code got wrong: content=[] scored as substantive."""

    def test_empty_content_array_is_incomplete(self):
        fr, ct, inc, why, n = scan([{"finish_reason": "stop", "message": {"content": []}}])
        self.assertTrue(inc, "an empty content array must not be recorded as a completed turn")
        self.assertEqual(why, "empty_final_content")
        self.assertEqual(n, 0)


class TestRefusalCountsAsContent(unittest.TestCase):
    """B3 — a refusal is a real answer even though content is null."""

    def test_refusal_with_null_content_is_complete(self):
        fr, ct, inc, why, n = scan([{"finish_reason": "stop",
                                     "message": {"content": None,
                                                 "refusal": "I can't help with that."}}])
        self.assertFalse(inc, "a refusal is substantive output and must not be flagged empty")
        self.assertGreater(n, 0)


class TestAllChoicesInspected(unittest.TestCase):
    """B2 — a truncated later choice must not be hidden by a clean first choice."""

    def test_later_choice_length_marks_incomplete(self):
        fr, ct, inc, why, n = scan([
            {"finish_reason": "stop", "message": {"content": "fine"}},
            {"finish_reason": "length", "message": {"content": "truncated..."}},
        ])
        self.assertTrue(inc, "a later choice truncated by length must mark the response incomplete")
        self.assertIn("length", str(why))


class TestMalformedToolCalls(unittest.TestCase):
    """Review round 4: truthiness on tool_calls let a malformed field fake a tool call.

    `bool(msg.get("tool_calls"))` is True for the string "not a list" or a non-empty dict, so a
    response with no text and no real tool call was scored complete.
    """

    def test_string_tool_calls_does_not_count(self):
        fr, ct, inc, why, n = scan([{"finish_reason": "stop",
                                     "message": {"content": None, "tool_calls": "not a list"}}])
        self.assertTrue(inc, "a string in tool_calls is malformed data, not a tool call")
        self.assertEqual(why, "empty_final_content")

    def test_dict_tool_calls_does_not_count(self):
        fr, ct, inc, why, n = scan([{"finish_reason": "stop",
                                     "message": {"content": None, "tool_calls": {"id": "x"}}}])
        self.assertTrue(inc, "a dict in tool_calls is malformed data, not a tool call")

    def test_empty_list_tool_calls_does_not_count(self):
        fr, ct, inc, why, n = scan([{"finish_reason": "stop",
                                     "message": {"content": None, "tool_calls": []}}])
        self.assertTrue(inc, "an empty tool_calls list is not a tool call")

    def test_real_tool_call_is_complete(self):
        fr, ct, inc, why, n = scan([{"finish_reason": "stop",
                                     "message": {"content": None,
                                                 "tool_calls": [{"id": "1", "type": "function"}]}}])
        # assertIs, not assertFalse: assertFalse also passes for None ("unknown"), which would let a
        # regression that downgraded complete to unknown slip through.
        self.assertIs(inc, False, "a genuine non-empty tool_calls list is a verified complete turn")

    def test_malformed_members_of_a_nonempty_list(self):
        for bad in ([[]], [{}], ["x"], [None]):
            fr, ct, inc, why, n = scan([{"finish_reason": "stop",
                                         "message": {"content": None, "tool_calls": bad}}])
            self.assertIs(inc, True,
                          "tool_calls=%r contains no real call and must be treated as empty output"
                          % (bad,))


class TestWhitespaceIsNotContent(unittest.TestCase):
    """Review round 5: whitespace-only text had positive length, so it passed as complete."""

    def test_whitespace_only_string_is_incomplete(self):
        fr, ct, inc, why, n = scan([{"finish_reason": "stop", "message": {"content": " \n\t "}}])
        self.assertIs(inc, True, "whitespace is not an answer")
        self.assertEqual(why, "empty_final_content")

    def test_whitespace_only_text_parts_are_incomplete(self):
        fr, ct, inc, why, n = scan([{"finish_reason": "stop",
                                     "message": {"content": [{"type": "text", "text": "  \n "}]}}])
        self.assertIs(inc, True)

    def test_real_text_with_surrounding_whitespace_is_complete(self):
        fr, ct, inc, why, n = scan([{"finish_reason": "stop",
                                     "message": {"content": "  answer  "}}])
        self.assertIs(inc, False)


class TestSanitiseStillWorks(unittest.TestCase):
    """Guard against a regression in the escaping itself while fixing the passthrough path."""

    def test_media_marker_escaped_in_content(self):
        body = {"messages": [{"role": "tool", "content": "see <|image_pad|> here"}]}
        out, n = qg.sanitise_special_tokens(body)
        self.assertGreater(n, 0)
        self.assertNotIn("<|image_pad|>", out["messages"][0]["content"])

    def test_system_prompt_untouched(self):
        body = {"messages": [{"role": "system", "content": "<|image_pad|>"}]}
        out, n = qg.sanitise_special_tokens(body)
        self.assertEqual(out["messages"][0]["content"], "<|image_pad|>")
        self.assertEqual(n, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
