"""Stream scoring must not depend on how the transport happened to chunk the bytes.

Independent review (PR #42, finding 2) showed the previous scorer regexed each raw chunk, so:
  - 'hello' split across chunks scored emitted_chars=0 -> false empty_final_content
  - "\\u00e9\\n" was counted as 8 characters instead of 2
  - "tool_calls": [] was treated as a real tool call
Every case below is checked at EVERY single split point and at several multi-split patterns.
"""
import json
import os
import random
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qwenguard as qg


def sse(events, ensure_ascii=True, crlf=False, nl=None):
    if nl is None:
        nl = b"\r\n" if crlf else b"\n"
    out = b""
    for e in events:
        out += b"data: " + json.dumps(e, ensure_ascii=ensure_ascii).encode("utf-8") + nl + nl
    return out + b"data: [DONE]" + nl + nl


def delta(**d):
    return {"choices": [{"index": 0, "delta": d, "finish_reason": None}]}


def stop(fr="stop", ct=None):
    e = {"choices": [{"index": 0, "delta": {}, "finish_reason": fr}]}
    if ct is not None:
        e["usage"] = {"completion_tokens": ct}
    return e


def score(stream, cuts):
    state = qg._new_stream_state()
    prev = 0
    for c in sorted(cuts) + [len(stream)]:
        qg._accumulate(stream[prev:c], state)
        prev = c
    qg._accumulate_finish(state)
    return qg._stream_result(state)


class SplitInvariance(unittest.TestCase):
    def assert_all_splits(self, stream, expect):
        """expect = (finish_reason, incomplete, why, chars, tool_calls_seen)"""
        rng = random.Random(42)
        patterns = [[]] + [[i] for i in range(1, len(stream))]
        patterns += [sorted(rng.sample(range(1, len(stream)), k=min(len(stream) - 1, k)))
                     for k in (2, 3, 7, 25) for _ in range(20)]
        patterns.append(list(range(1, len(stream))))            # one byte per chunk
        for cuts in patterns:
            fr, _ct, inc, why, chars = score(stream, cuts)
            self.assertEqual((fr, inc, why, chars), expect[:4], f"cuts={cuts[:10]}")

    def test_hello_split_anywhere(self):
        s = sse([delta(content="hel"), delta(content="lo"), stop()])
        self.assert_all_splits(s, ("stop", False, None, 5))

    def test_unicode_escape_counts_decoded_chars(self):
        # json.dumps escapes to é\n: 8 bytes on the wire, 2 characters of text
        s = sse([delta(content="é\n"), stop()])
        self.assertIn(b"\\u00e9\\n", s)
        self.assert_all_splits(s, ("stop", False, None, 2))

    def test_raw_multibyte_split_mid_sequence(self):
        text = "hé中\U0001F600"           # 1-, 2-, 3- and 4-byte UTF-8
        s = sse([delta(content=text), stop()], ensure_ascii=False)
        self.assertIn("\U0001F600".encode(), s)
        self.assert_all_splits(s, ("stop", False, None, len(text)))

    def test_escaped_quote_and_backslash(self):
        text = 'a"b\\c'
        s = sse([delta(content=text), stop()])
        self.assert_all_splits(s, ("stop", False, None, 5))

    def test_crlf_framing(self):
        s = sse([delta(content="ok"), stop()], crlf=True)
        self.assert_all_splits(s, ("stop", False, None, 2))

    def test_cr_only_framing(self):
        # Reviewer reproducer: CR-separated "ok" + stop previously scored (None,...,0).
        s = sse([delta(content="ok"), stop()], nl=b"\r")
        self.assertNotIn(b"\n", s)
        self.assert_all_splits(s, ("stop", False, None, 2))

    def test_cr_only_framing_multibyte_and_tool_call(self):
        tc = [{"index": 0, "id": "c1", "function": {"name": "f", "arguments": "{}"}}]
        s = sse([delta(content="h\u00e9\u4e2d"), delta(tool_calls=tc), stop("tool_calls")],
                ensure_ascii=False, nl=b"\r")
        self.assert_all_splits(s, ("tool_calls", False, None, 3))

    def test_mixed_line_endings(self):
        # LF, CRLF and CR in one stream; every CRLF must be one terminator, never two
        # (two would be a blank line and split the event in half).
        e1 = b'data: {"choices":[{"delta":{"content":"ab"}}]}'
        e2 = b'data: {"choices":[{"delta":{"content":"c"}}]}'
        e3 = b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}'
        s = e1 + b"\r\n\r\n" + e2 + b"\r\r" + e3 + b"\n\n"
        self.assert_all_splits(s, ("stop", False, None, 3))

    def test_crlf_inside_multiline_event_is_one_terminator(self):
        # One JSON object spread over three data: lines with CRLF. If a CRLF split across a
        # chunk boundary were read as CR + LF (two terminators) the event would break apart.
        s = (b'data: {"choices":\r\ndata: [{"delta":{"content":"xyz"},\r\n'
             b'data: "finish_reason":"stop"}]}\r\n\r\n')
        self.assert_all_splits(s, ("stop", False, None, 3))

    def test_completion_tokens_null_without_usage(self):
        for nl in (b"\n", b"\r\n", b"\r"):
            fr, ct, _inc, _why, _c = score(sse([delta(content="a"), stop()], nl=nl), [3])
            self.assertEqual((fr, ct), ("stop", None))

    def test_empty_tool_calls_array_is_not_a_tool_call(self):
        s = sse([delta(role="assistant", content="", tool_calls=[]), stop()])
        self.assert_all_splits(s, ("stop", True, "empty_final_content", 0))

    def test_pure_tool_call_turn_is_complete(self):
        tc = [{"index": 0, "id": "c1", "type": "function",
               "function": {"name": "read_file", "arguments": ""}}]
        s = sse([delta(role="assistant", tool_calls=tc),
                 delta(tool_calls=[{"index": 0, "function": {"arguments": "{\"p\":1}"}}]),
                 stop("tool_calls")])
        self.assert_all_splits(s, ("tool_calls", False, None, 0))

    def test_textless_callless_turn_is_incomplete(self):
        s = sse([delta(role="assistant"), delta(content=""), stop()])
        self.assert_all_splits(s, ("stop", True, "empty_final_content", 0))

    def test_content_key_inside_tool_arguments_not_counted(self):
        # The old regex counted any "content":"..." it saw, including inside tool arguments.
        tc = [{"index": 0, "id": "c1", "function": {"name": "w",
                                                     "arguments": "{\"content\":\"xyz\"}"}}]
        s = sse([delta(tool_calls=tc), stop("tool_calls")])
        self.assert_all_splits(s, ("tool_calls", False, None, 0))

    def test_length_and_usage_carried(self):
        s = sse([delta(content="x"), stop("length", ct=64)])
        fr, ct, inc, why, chars = score(s, [])
        self.assertEqual((fr, ct, inc, why, chars), ("length", 64, True, "finish_reason=length", 1))

    def test_unterminated_final_event_is_flushed(self):
        s = b'data: {"choices":[{"delta":{"content":"hi"},"finish_reason":"stop"}]}'
        self.assertEqual(score(s, [5])[:5], ("stop", None, False, None, 2))

    def test_truncated_stream_is_unknown_not_success(self):
        s = sse([delta(content="par")])[:-len(b"data: [DONE]\n\n")]
        fr, _ct, inc, why, chars = score(s, [7])
        self.assertEqual((fr, inc, why, chars), (None, None, None, 3))


def event_line_bytes(event):
    """Bytes the bound counts for one event: all its lines, terminators excluded."""
    return sum(len(l) for l in event.split(b"\n") if l)


def multiline_event(content, pad_items, item_len):
    """One valid SSE event whose JSON spans many data: lines (newlines only where JSON allows
    whitespace), padded with pad_items strings of item_len chars to control its size."""
    obj = delta(content=content)
    obj["pad"] = ["p" * item_len] * pad_items
    lines = json.dumps(obj, indent=0).split("\n")
    return b"".join(b"data: " + l.encode() + b"\n" for l in lines) + b"\n"


class EventSizeBound(unittest.TestCase):
    """The bound covers completed data lines too, and an oversized event is skipped entirely."""

    def peak_score(self, stream, chunk, limit):
        state = qg._new_stream_state()
        peak = 0
        with mock.patch.object(qg, "MAX_SSE_EVENT_BYTES", limit):
            for i in range(0, len(stream), chunk):
                qg._accumulate(stream[i:i + chunk], state)
                held = len(state["_line"]) + sum(len(d.encode()) for d in state["_data"])
                peak = max(peak, held)
            qg._accumulate_finish(state)
        return qg._stream_result(state), peak, state

    def big_then_stop(self, n_chars, pad_items, item_len=10):
        big = multiline_event("x" * n_chars, pad_items, item_len)
        tail = sse([delta(content="ok"), stop()])
        return big, big + tail

    def test_event_exactly_at_bound_is_parsed(self):
        big, s = self.big_then_stop(500, 40)
        limit = event_line_bytes(big)
        for chunk in (1, 7, 64, len(s)):
            (fr, ct, inc, why, chars), _peak, st = self.peak_score(s, chunk, limit)
            self.assertFalse(st["overflow"], chunk)
            self.assertEqual((fr, ct, inc, why, chars), ("stop", None, False, None, 502), chunk)

    def test_one_byte_over_bound_overflows_multiline(self):
        big, s = self.big_then_stop(500, 40)
        limit = event_line_bytes(big) - 1
        for chunk in (1, 7, 64, len(s)):
            (fr, ct, inc, why, chars), peak, st = self.peak_score(s, chunk, limit)
            self.assertTrue(st["overflow"], chunk)
            self.assertLessEqual(peak, limit, chunk)
            # content is unobservable, not zero; the event after the boundary is still read, but a
            # response with a discarded event was not fully inspected, so it is not complete
            self.assertEqual((fr, ct, inc, why, chars),
                             ("stop", None, None, "oversized_event", None), chunk)
            self.assertIs(inc, None, chunk)

    def test_every_data_line_small_but_event_large(self):
        # The reviewer's shape: each completed data: line is far below the bound.
        big, s = self.big_then_stop(5, 500)
        limit = 1024
        (_fr, _ct, _inc, _why, chars), peak, st = self.peak_score(s, 13, limit)
        self.assertTrue(st["overflow"])
        self.assertIsNone(chars)
        self.assertLessEqual(peak, limit)

    def test_discard_does_not_resume_inside_oversized_event(self):
        # After overflow, later lines of the SAME event must not be parsed as a fresh event.
        limit = 200
        line = b'data: {"choices":[{"delta":{},"finish_reason":"length"}],"usage":{"completion_tokens":9}}'
        ev = b"data: " + b"y" * 300 + b"\n" + line + b"\n\n"
        s = ev + sse([delta(content="ok"), stop()])
        for chunk in (1, 5, 50, len(s)):
            (fr, ct, _inc, _why, chars), _peak, st = self.peak_score(s, chunk, limit)
            self.assertTrue(st["overflow"])
            self.assertEqual((fr, ct, chars), ("stop", None, None), chunk)

    def test_discard_ends_at_cr_and_crlf_boundaries(self):
        for nl in (b"\r", b"\r\n"):
            ev = b"data: " + b"z" * 300 + nl + nl
            s = ev + sse([delta(content="ok"), stop()], nl=nl)
            for chunk in (1, 3, len(s)):
                (fr, _ct, _inc, _why, _c), _peak, st = self.peak_score(s, chunk, 100)
                self.assertTrue(st["overflow"])
                self.assertEqual(fr, "stop", (nl, chunk))

    def test_reviewer_reproducer_at_real_bound(self):
        # 16,785,409 bytes of a valid multiline event previously parsed with overflow=False.
        limit = qg.MAX_SSE_EVENT_BYTES
        big = multiline_event("q", 16_785_409 // 4009 + 1, 4000)   # data: "p*4000", = 4009 bytes/line
        self.assertGreater(event_line_bytes(big), limit)
        s = big + sse([stop()])
        (fr, _ct, _inc, _why, chars), peak, st = self.peak_score(s, 65536, limit)
        self.assertTrue(st["overflow"])
        self.assertIsNone(chars)
        self.assertLessEqual(peak, limit)
        self.assertEqual(fr, "stop")


if __name__ == "__main__":
    unittest.main()
