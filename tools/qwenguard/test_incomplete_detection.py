"""Response-integrity tests: an empty final response is not a successful turn.

Added after independent review (Codex, 2026-12-07) reproduced the following: a response
carrying `finish_reason="stop"` and no content was recorded with `incomplete=False`, i.e.
a turn that emitted nothing was indistinguishable from a completed turn. Trusting
`finish_reason` alone is exactly the "false engineering completion" failure class the
mission requires a control for.

Rules under test:
    finish_reason in {length, content_filter}     -> incomplete, reason finish_reason=<fr>
    finish_reason missing                          -> unknown (None), never success
    stop with no content and no tool_calls         -> incomplete, reason empty_final_content
    stop with content, or with tool_calls          -> complete
"""
import sys
import unittest

sys.path.insert(0, ".")
import qwenguard as qg


class TestMark(unittest.TestCase):
    def test_stop_with_content_is_complete(self):
        fr, ct, inc, why = qg._mark("stop", 10, content_chars=42, has_tool_calls=False)
        self.assertEqual((fr, ct, inc, why), ("stop", 10, False, None))

    def test_stop_with_no_content_and_no_tools_is_incomplete(self):
        fr, ct, inc, why = qg._mark("stop", 10, content_chars=0, has_tool_calls=False)
        self.assertTrue(inc)
        self.assertEqual(why, "empty_final_content")

    def test_stop_with_tool_calls_and_no_content_is_complete(self):
        # A pure tool-call turn legitimately carries no assistant text.
        fr, ct, inc, why = qg._mark("stop", 10, content_chars=0, has_tool_calls=True)
        self.assertFalse(inc)
        self.assertIsNone(why)

    def test_length_is_incomplete(self):
        _, _, inc, why = qg._mark("length", 10, content_chars=99, has_tool_calls=False)
        self.assertTrue(inc)
        self.assertEqual(why, "finish_reason=length")

    def test_content_filter_is_incomplete(self):
        _, _, inc, _ = qg._mark("content_filter", 10, content_chars=0, has_tool_calls=False)
        self.assertTrue(inc)

    def test_missing_finish_reason_is_unknown_not_success(self):
        _, _, inc, why = qg._mark(None, None, content_chars=0, has_tool_calls=False)
        self.assertIsNone(inc)
        self.assertIsNone(why)

    def test_unknown_content_count_does_not_invent_incompleteness(self):
        # When content length is unobservable we must not claim a failure we cannot prove.
        _, _, inc, why = qg._mark("stop", 10, content_chars=None, has_tool_calls=False)
        self.assertIs(inc, None)          # nor claim a success: unobserved is unknown
        self.assertIsNone(why)


class TestScanJson(unittest.TestCase):
    def _resp(self, content, tool_calls=None, fr="stop"):
        msg = {"role": "assistant", "content": content}
        if tool_calls:
            msg["tool_calls"] = tool_calls
        return {"choices": [{"finish_reason": fr, "message": msg}],
                "usage": {"completion_tokens": 7}}

    def test_empty_content_stop(self):
        _, _, inc, why, _c = qg._scan_json(self._resp(""))
        self.assertTrue(inc)
        self.assertEqual(why, "empty_final_content")

    def test_null_content_stop(self):
        _, _, inc, why, _c = qg._scan_json(self._resp(None))
        self.assertTrue(inc)
        self.assertEqual(why, "empty_final_content")

    def test_normal_content(self):
        _, _, inc, why, _c = qg._scan_json(self._resp("done"))
        self.assertFalse(inc)
        self.assertIsNone(why)

    def test_tool_call_only_turn(self):
        _, _, inc, why, _c = qg._scan_json(
            self._resp(None, tool_calls=[{"id": "c1", "function": {"name": "f"}}]))
        self.assertFalse(inc)

    def test_malformed_payload_is_unknown(self):
        fr, ct, inc, why, _c = qg._scan_json({"choices": "not-a-list"})
        # The property that matters is that a payload we cannot read is never reported complete
        # (False) nor incomplete (True) - it is unknown. The reason is now explicit rather than
        # absent, which is a stricter assertion than the original "why is None".
        self.assertIsNone(inc, "an unreadable payload must be unknown, not a verdict")
        self.assertEqual((fr, ct), (None, None))
        self.assertEqual(why, "no_choices")


class TestScanStream(unittest.TestCase):
    def test_accumulated_content_then_stop_is_complete(self):
        tail = b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        _, _, inc, why, _c = qg._scan_stream(tail, content_chars=120, has_tool_calls=False)
        self.assertFalse(inc)

    def test_no_content_at_all_is_incomplete(self):
        tail = b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        _, _, inc, why, _c = qg._scan_stream(tail, content_chars=0, has_tool_calls=False)
        self.assertTrue(inc)
        self.assertEqual(why, "empty_final_content")

    def test_length_stream_is_incomplete(self):
        tail = b'data: {"choices":[{"delta":{},"finish_reason":"length"}]}\n\n'
        _, _, inc, why, _c = qg._scan_stream(tail, content_chars=500, has_tool_calls=False)
        self.assertTrue(inc)
        self.assertEqual(why, "finish_reason=length")


class TestAccumulate(unittest.TestCase):
    def test_counts_content_deltas_across_chunks(self):
        state = {"chars": 0, "tool_calls": False}
        qg._accumulate(b'data: {"choices":[{"delta":{"content":"hel"}}]}\n\n', state)
        qg._accumulate(b'data: {"choices":[{"delta":{"content":"lo"}}]}\n\n', state)
        self.assertEqual(state["chars"], 5)
        self.assertFalse(state["tool_calls"])

    def test_detects_tool_calls(self):
        state = {"chars": 0, "tool_calls": False}
        qg._accumulate(b'data: {"choices":[{"delta":{"tool_calls":[{"id":"c1"}]}}]}\n\n', state)
        self.assertTrue(state["tool_calls"])


if __name__ == "__main__":
    unittest.main()
