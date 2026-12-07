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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qwenguard as qg


def sse(events, ensure_ascii=True, crlf=False):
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


if __name__ == "__main__":
    unittest.main()
