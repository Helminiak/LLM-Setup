"""The completeness invariant (see the classification block in qwenguard.py), pinned as a property.

Every row is scored by BOTH the JSON path and the streaming path, and compared by identity:
assertFalse would also accept None ("unknown").
"""
import itertools
import json
import sys
import unicodedata
import unittest

import qwenguard as qg

COMPLETE, INCOMPLETE, UNKNOWN = False, True, None

CALL = {"index": 0, "id": "c1", "type": "function", "function": {"name": "f", "arguments": "{}"}}
INVISIBLE = ["", " \n\t ", "​", "‌", "‍", "﻿", " ", "⁠", "­",
             "‎", "ㅤ", "⠀", "️", "\x00", " ​‍﻿ "]
NOT_CALLS = ["not a list", {"id": "x"}, [], [[]], [{}], ["x"], [None], [{"foo": "bar"}],
             [{"index": 0}], [{"id": ""}], [{"id": "  "}], [{"id": "​"}], [{"id": 7}],
             [{"function": {}}], [{"function": {"name": ""}}], [{"function": "f"}]]

# (label, message, finish reasons in arrival order, completion_tokens, expected)
CASES = [
    ("text", {"content": "answer"}, ["stop"], None, COMPLETE),
    ("text+usage", {"content": "answer"}, ["stop"], 3, COMPLETE),
    ("padded text", {"content": "​ a ﻿"}, ["stop"], 3, COMPLETE),
    ("punctuation", {"content": "."}, ["stop"], 1, COMPLETE),
    ("emoji", {"content": "\U0001F600"}, ["stop"], 1, COMPLETE),
    ("parts", {"content": [{"type": "text", "text": "a"}]}, ["stop"], 1, COMPLETE),
    ("refusal", {"content": None, "refusal": "No."}, ["stop"], 2, COMPLETE),
    ("tool call", {"content": None, "tool_calls": [CALL]}, ["tool_calls"], 9, COMPLETE),
    ("id only", {"tool_calls": [{"id": "1"}]}, ["stop"], 9, COMPLETE),
    ("name only", {"tool_calls": [{"function": {"name": "f"}}]}, ["tool_calls"], 9, COMPLETE),
    ("function_call", {"function_call": {"name": "f"}}, ["function_call"], 9, COMPLETE),

    ("content []", {"content": []}, ["stop"], None, INCOMPLETE),
    ("content null", {"content": None}, ["stop"], None, INCOMPLETE),
    ("empty, 0 tokens", {"content": ""}, ["stop"], 0, INCOMPLETE),
    ("length", {"content": "partial"}, ["length"], 9, INCOMPLETE),
    ("filtered", {"content": "partial"}, ["content_filter"], 9, INCOMPLETE),
    ("length then stop", {"content": "x"}, ["length", "stop"], 9, INCOMPLETE),
    ("stop then length", {"content": "x"}, ["stop", "length"], 9, INCOMPLETE),
    ("odd then length", {"content": "x"}, ["odd", "length"], 9, INCOMPLETE),

    ("no finish", {"content": "x"}, [], 9, UNKNOWN),
    ("odd finish", {"content": "x"}, ["something_new"], 9, UNKNOWN),
    ("odd finish, empty", {"content": ""}, ["something_new"], 9, UNKNOWN),
    ("blank finish", {"content": "x"}, [""], 9, UNKNOWN),
    ("non-string finish", {"content": "x"}, [["stop"]], 9, UNKNOWN),
    ("odd then stop", {"content": "x"}, ["odd", "stop"], 9, UNKNOWN),
    ("text, 0 tokens", {"content": "x"}, ["stop"], 0, UNKNOWN),
    ("call, 0 tokens", {"tool_calls": [CALL]}, ["tool_calls"], 0, UNKNOWN),
    ("negative tokens", {"content": "x"}, ["stop"], -1, UNKNOWN),
    ("string tokens", {"content": "x"}, ["stop"], "0", UNKNOWN),
    ("bool tokens", {"content": "x"}, ["stop"], True, UNKNOWN),
    ("claims call, none", {"content": "x"}, ["tool_calls"], 9, UNKNOWN),
    ("numeric content", {"content": 5}, ["stop"], 9, UNKNOWN),
    ("unread part", {"content": [{"type": "image"}]}, ["stop"], 9, UNKNOWN),
    ("text + unread part", {"content": ["a", 5]}, ["stop"], 9, UNKNOWN),
]
CASES += [(f"invisible {v!r}", {"content": v}, ["stop"], None, INCOMPLETE) for v in INVISIBLE]
CASES += [(f"invisible part {v!r}", {"content": [{"text": v}]}, ["stop"], None, INCOMPLETE)
          for v in INVISIBLE]
CASES += [(f"invisible refusal {v!r}", {"content": None, "refusal": v}, ["stop"], None, INCOMPLETE)
          for v in INVISIBLE]
CASES += [(f"malformed refusal {v!r}", {"content": None, "refusal": v}, ["stop"], None, INCOMPLETE)
          for v in (True, 1, ["no"], {"a": 1})]
CASES += [(f"not a call {v!r}", {"content": None, "tool_calls": v}, ["stop"], None, INCOMPLETE)
          for v in NOT_CALLS]


# F2: marks are visible text; the invisible ones are not
MARKS = ["\u093e", "\u0301", "\u20dd", "\u093e\u093f"]
CASES += [(f"mark {v!r}", {"content": v}, ["stop"], 1, COMPLETE) for v in MARKS]
CASES += [(f"invisible mark {v!r}", {"content": v}, ["stop"], None, INCOMPLETE)
          for v in ("\u034f", "\u17b4", "\u180b", "\ufe00", "\U000e0100")]

# F3: valid text does not outvote an output field that cannot be read
CASES += [(f"text + bad refusal {v!r}", {"content": "a", "refusal": v}, ["stop"], 9, UNKNOWN)
          for v in (True, 0, 1, [], ["no"], {})]
CASES += [(f"text + bad tool_calls {v!r}", {"content": "a", "tool_calls": v}, ["stop"], 9, UNKNOWN)
          for v in NOT_CALLS + ["", 0, {}, [CALL, "x"], [{**CALL, "index": "0"}],
                                [{"id": "c", "function": {"name": "f", "arguments": 5}}],
                                [CALL, {"index": 1, "function": {"arguments": "{}"}}]]
          if v != []]
CASES += [(f"text + bad function_call {v!r}", {"content": "a", "function_call": v}, ["stop"], 9,
           UNKNOWN) for v in ("f", [], {}, {"name": 7})]
CASES += [("text + empty tool_calls", {"content": "a", "tool_calls": []}, ["stop"], 9, COMPLETE),
          ("text + null fields", {"content": "a", "tool_calls": None, "refusal": None,
                                  "function_call": None}, ["stop"], 9, COMPLETE)]


def via_json(message, reasons, ct):
    """A JSON body holds one finish reason per choice."""
    choice = {"message": message}
    if reasons:
        choice["finish_reason"] = reasons[0]
    body = {"choices": [choice]}
    if ct is not None:
        body["usage"] = {"completion_tokens": ct}
    return qg._scan_json(body)


def sse(*events):
    return b"".join(b"data: " + (e if isinstance(e, bytes) else json.dumps(e).encode()) + b"\n\n"
                    for e in events)


def event(delta=None, fr=None, index=0):
    return {"choices": [{"index": index, "delta": delta or {}, "finish_reason": fr}]}


def score_stream(raw):
    state = qg._new_stream_state()
    qg._accumulate(raw, state)
    qg._accumulate_finish(state)
    return qg._stream_result(state)


def via_stream(message, reasons, ct):
    events = [event(message)] + [event(fr=r) for r in reasons]
    if ct is not None:
        events.append({"choices": [], "usage": {"completion_tokens": ct}})
    return score_stream(sse(*events, b"[DONE]"))


class TestTable(unittest.TestCase):
    def test_json_path(self):
        for label, message, reasons, ct, want in CASES:
            if len(reasons) > 1:
                continue
            with self.subTest(label):
                self.assertIs(via_json(message, reasons, ct)[2], want)

    def test_stream_path(self):
        for label, message, reasons, ct, want in CASES:
            with self.subTest(label):
                self.assertIs(via_stream(message, reasons, ct)[2], want)

    def test_paths_agree_on_the_whole_tuple(self):
        for label, message, reasons, ct, _ in CASES:
            if len(reasons) <= 1:
                with self.subTest(label):
                    self.assertEqual(via_json(message, reasons, ct),
                                     via_stream(message, reasons, ct))


class TestProperty(unittest.TestCase):
    def test_complete_iff_every_condition_holds(self):
        """Exhaustive product against the invariant restated independently of the implementation."""
        outputs = {"text": {"content": "a"}, "call": {"tool_calls": [CALL]},
                   "blank": {"content": "​"}, "unread": {"content": 5}}
        reasons = [[], ["stop"], ["tool_calls"], ["length"], ["odd"], ["length", "stop"]]
        for (name, msg), frs, ct in itertools.product(outputs.items(), reasons, [None, 0, 4]):
            complete = (name in ("text", "call") and ct != 0
                        and (frs == ["stop"] or (frs == ["tool_calls"] and name == "call")))
            truncated = "length" in frs or (name == "blank" and frs in (["stop"], ["tool_calls"]))
            want = COMPLETE if complete else INCOMPLETE if truncated else UNKNOWN
            with self.subTest(output=name, reasons=frs, ct=ct):
                self.assertIs(via_stream(msg, frs, ct)[2], want)

    def test_no_separator_or_control_or_format_is_substance(self):
        wrong = [hex(i) for i in range(sys.maxunicode + 1)
                 if unicodedata.category(chr(i))[0] in "ZC" and qg._substance(chr(i))]
        self.assertEqual(wrong, [])

    def test_one_bad_choice_prevents_complete_in_either_order(self):
        good = {"finish_reason": "stop", "message": {"content": "a"}}
        for bad, want in [({"finish_reason": "length", "message": {"content": "a"}}, INCOMPLETE),
                          ({"finish_reason": "stop", "message": {"content": "​"}}, INCOMPLETE),
                          ({"message": {"content": "a"}}, UNKNOWN),
                          ({"finish_reason": "stop"}, UNKNOWN),
                          ("junk", UNKNOWN)]:
            for pair in ([good, bad], [bad, good]):
                with self.subTest(pair=pair):
                    self.assertIs(qg._scan_json({"choices": pair})[2], want)

    def test_stream_choices_are_judged_separately(self):
        a, stop = {"content": "a"}, "stop"
        self.assertIs(score_stream(sse(event(a, stop, 0), event({}, stop, 1)))[2], INCOMPLETE)
        self.assertIs(score_stream(sse(event(a, stop, 0), event(a, None, 1)))[2], UNKNOWN)
        self.assertIs(score_stream(sse(event(a, stop, 0), event(a, stop, 1)))[2], COMPLETE)

    def test_anything_unread_in_a_stream_prevents_complete(self):
        good = event({"content": "a"}, "stop")
        for junk in (b"{truncated", b"[1]", b'"x"', b'{"a":"\xff"}', {"error": {"code": 500}},
                     {"choices": "junk"}, {"choices": ["junk"]},
                     {"choices": [{"delta": "junk"}]}, {"choices": [{"index": "0"}]}):
            for raw in (sse(good, junk), sse(junk, good)):
                with self.subTest(raw=raw):
                    self.assertIs(score_stream(raw)[2], UNKNOWN)
                    self.assertIs(qg._scan_stream(raw)[2], UNKNOWN)

    def test_choices_sharing_an_index_are_judged_separately(self):
        a = {"content": "a"}
        for second, reason, want in [({"content": ""}, "stop", INCOMPLETE),
                                     (a, "length", INCOMPLETE), (a, None, UNKNOWN),
                                     (a, "stop", COMPLETE)]:
            for pair in ([(a, "stop"), (second, reason)], [(second, reason), (a, "stop")]):
                with self.subTest(pair=pair):
                    stream = {"choices": [{"index": 0, "delta": d, "finish_reason": f}
                                          for d, f in pair]}
                    body = {"choices": [{"index": 0, "message": d, "finish_reason": f}
                                        for d, f in pair]}
                    self.assertIs(score_stream(sse(stream))[2], want)
                    self.assertIs(qg._scan_json(body)[2], want)

    def test_unreadable_field_in_any_choice_prevents_complete(self):
        good = event({"content": "a"}, "stop", 0)
        bad = event({"content": "a", "tool_calls": "x"}, "stop", 1)
        for pair in ([good, bad], [bad, good]):
            with self.subTest(pair=pair):
                self.assertIs(score_stream(sse(*pair))[2], UNKNOWN)

    def test_tool_call_split_across_deltas(self):
        head = {"index": 0, "id": "c1", "function": {"name": "f", "arguments": ""}}
        tail = {"index": 0, "function": {"arguments": "{}"}}
        for frags in ([head, tail], [tail, head]):
            raw = sse(*[event({"tool_calls": [f]}) for f in frags], event(fr="tool_calls"))
            with self.subTest(frags=frags):
                self.assertIs(score_stream(raw)[2], COMPLETE)

    def test_no_later_usage_report_hides_a_contradicting_one(self):
        def usage(n):
            return {"choices": [], "usage": {"completion_tokens": n}}
        text = event({"content": "a"}, "stop")
        for reports, want in [((0, 5), UNKNOWN), ((5, 0), UNKNOWN), ((0, 0, 5), UNKNOWN),
                              ((-1, 5), UNKNOWN), (("0", 5), UNKNOWN), ((3, 5), COMPLETE)]:
            events = [usage(n) for n in reports]
            for raw in (sse(text, *events), sse(*events, text), sse(events[0], text, *events[1:])):
                with self.subTest(reports=reports, raw=raw):
                    self.assertIs(score_stream(raw)[2], want)
                    self.assertIs(qg._scan_stream(raw)[2], want)

    def test_response_without_a_message_is_unknown(self):
        # e.g. /v1/completions, whose choices carry `text`: not read, so neither verdict is earned
        body = {"choices": [{"finish_reason": "stop", "text": "hello"}]}
        self.assertIs(qg._scan_json(body)[2], UNKNOWN)

    def test_whitespace_split_across_deltas(self):
        blank = sse(event({"content": " "}), event({"content": "​\n"}), event(fr="stop"))
        self.assertIs(score_stream(blank)[2], INCOMPLETE)
        self.assertIs(qg._scan_stream(blank)[2], INCOMPLETE)


if __name__ == "__main__":
    unittest.main()
