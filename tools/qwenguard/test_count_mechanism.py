"""Which counting mechanism an upstream has, and that the record never claims more than it provides.

Owner requirement: "Do not approximate token counts and label them exact."

Facts these tests encode (observed 2026-12-08 against the live basalt 0.7.1 lane on :19297, read-only;
reproduce with probe_basalt_counting.py):
  - POST /v1/chat/completions/input_tokens -> HTTP 404 {"error": {... "code": "unknown_url" ...}}
  - GET /props carries {"basalt": {"version": "0.7.1", ...}, "chat_template": "qwen4 encoder (...)"}
  - /apply-template + /tokenize is vocabulary-exact for the joined text but is not the generation token
    stream (29 vs 33 for a message holding control-token text), so the guard does not use it.

Three outcomes must stay distinguishable:
  counted       upstream counter answered -> budget allocated and enforced
  no_mechanism  upstream has no counter (404/405/501) -> forward, budget declared unenforced
  failed        counter exists but broke -> forward, budget declared unenforced

The handler is driven directly with the upstream stubbed; nothing touches a network.
"""
import io
import json
import os
import socket
import sys
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qwenguard as qg

BASALT_404_BODY = (b'{"error": {"type": "invalid_request_error", "param": null, "code": "unknown_url", '
                   b'"message": "Invalid URL (POST /v1/chat/completions/input_tokens)"}}')
BASALT_PROPS = {
    "basalt": {"version": "0.7.1", "capabilities": ["answer_now", "logprobs", "documents", "video"]},
    "build_info": "basalt 0.7.1",
    "chat_template": "qwen4 encoder (serve/models/qwen4_encoding.py)",
    "default_generation_settings": {"n_ctx": 524288, "params": {}},
}
LLAMA_PROPS = {"build_info": "b9999", "default_generation_settings": {"n_ctx": 262144}}
CTX = 524288
NO_BUDGET_KEYS = ("prompt_tokens", "reasoning_budget", "max_tokens", "answer_space")


def http_error(code, body=b""):
    return urllib.error.HTTPError(qg.UPSTREAM + qg.INPUT_TOKENS_PATH, code, "x", {}, io.BytesIO(body))


def request_body(**extra):
    b = {"model": "qwen4-35b-a3b", "stream": False,
         "messages": [{"role": "system", "content": "You are Hermes."},
                      {"role": "user", "content": "hello world"}]}
    b.update(extra)
    return b


def run_handler(post, props=None, body=None, require_forward=True):
    """post: a return value (dict) or an exception to raise from the counter call."""
    body = request_body() if body is None else body
    raw = json.dumps(body).encode()
    h = qg.Handler.__new__(qg.Handler)
    h.path = "/v1/chat/completions"
    h.headers = {"Content-Length": str(len(raw))}
    h.rfile = io.BytesIO(raw)
    h.wfile = io.BytesIO()
    forwarded, records, posted, props_calls = [], [], [], []

    def fake_post(path, payload, timeout=60):
        posted.append(path)
        if isinstance(post, BaseException):
            raise post
        return post

    def fake_props():
        props_calls.append(1)
        return props

    def fake_forward(self_, data, streaming):
        forwarded.append(json.loads(data))
        return ("stop", 5, False, None, 10)

    with mock.patch.object(qg, "_post", fake_post), \
         mock.patch.object(qg, "_upstream_props", fake_props), \
         mock.patch.object(qg, "_ctx_size", return_value=CTX), \
         mock.patch.object(qg.Handler, "_safe_forward", fake_forward), \
         mock.patch.object(qg, "log_record", records.append):
        h.do_POST()
    assert len(records) == 1, (records, forwarded)
    if require_forward:
        assert len(forwarded) == 1, (records, forwarded)
    return records[0], (forwarded[0] if forwarded else {}), posted, props_calls


class ExactCountPath(unittest.TestCase):
    """The upstream's own chat-template counter answered: the only path that allocates."""

    def setUp(self):
        self.rec, self.sent, self.posted, _ = run_handler({"input_tokens": 2310})

    def test_counter_route_is_the_upstream_input_tokens(self):
        self.assertEqual(self.posted, [qg.INPUT_TOKENS_PATH])

    def test_record_carries_count_and_its_true_label(self):
        self.assertEqual(self.rec["prompt_tokens"], 2310)
        self.assertEqual(self.rec["count_status"], "counted")
        self.assertEqual(self.rec["count_precision"], qg.COUNT_PRECISION_UPSTREAM)
        self.assertIs(self.rec["reasoning_budget_enforced"], True)
        self.assertIn(self.rec["action"], ("pass", "clamp"))
        self.assertNotIn("count_reason", self.rec)

    def test_allocated_budget_names_its_outcome(self):
        # A reader must be able to tell "a budget was computed and sent" from any other state.
        self.assertEqual(self.rec.get("budget_outcome"), "allocated")

    def test_budget_is_injected_and_fits_the_window(self):
        self.assertIsInstance(self.sent["reasoning_budget_tokens"], int)
        self.assertLessEqual(self.sent["max_tokens"], CTX - 2310)
        self.assertLess(self.sent["reasoning_budget_tokens"], self.sent["max_tokens"])


class NoMechanismBasalt(unittest.TestCase):
    """basalt 0.7.1: the counter route does not exist. Forward, say so precisely, enforce nothing."""

    def setUp(self):
        self.body = request_body(max_tokens=4096)
        self.rec, self.sent, _, self.props_calls = run_handler(
            http_error(404, BASALT_404_BODY), BASALT_PROPS, self.body)

    def test_status_is_no_mechanism_not_failed(self):
        self.assertEqual(self.rec["action"], "passthrough_no_count")
        self.assertEqual(self.rec["count_status"], "no_mechanism")
        self.assertNotIn("count_failed", self.rec)
        self.assertNotIn("counting failed", self.rec["count_reason"])

    def test_reason_names_route_status_backend_and_rejected_alternatives(self):
        r = self.rec["count_reason"]
        self.assertTrue(r.startswith("passthrough_no_count: no counting mechanism: "
                                     "POST /v1/chat/completions/input_tokens -> HTTP 404"), r)
        self.assertIn("unknown_url", r)                     # the upstream's own words, not ours
        self.assertIn("basalt 0.7.1", r)
        self.assertIn("qwen4 encoder", r)
        self.assertIn("/apply-template", r)
        self.assertIn("/tokenize", r)
        self.assertIn("/v1/messages/count_tokens", r)
        self.assertIn("not used because neither is exact", r)
        self.assertNotIn("not re-verified", r)              # 0.7.1 is the version actually inspected

    def test_budget_declared_unenforced_and_not_invented(self):
        self.assertIs(self.rec["reasoning_budget_enforced"], False)
        self.assertEqual(self.rec["count_precision"], "none")
        for k in NO_BUDGET_KEYS:
            self.assertNotIn(k, self.rec, k)
        self.assertNotIn("reasoning_budget_tokens", self.sent)
        self.assertEqual(self.sent["max_tokens"], 4096)     # client's own cap, untouched
        self.assertEqual(self.sent["messages"], self.body["messages"])

    def test_props_consulted_only_to_name_the_backend(self):
        self.assertEqual(len(self.props_calls), 1)

    def test_other_basalt_version_is_flagged_unverified(self):
        props = dict(BASALT_PROPS, basalt={"version": "0.8.0"})
        rec, _, _, _ = run_handler(http_error(404, BASALT_404_BODY), props)
        self.assertIn("not re-verified for 0.8.0", rec["count_reason"])

    def test_405_and_501_are_also_absent_routes(self):
        for code in (405, 501):
            rec, _, _, _ = run_handler(http_error(code), BASALT_PROPS)
            self.assertEqual(rec["count_status"], "no_mechanism", code)

    def test_unidentified_upstream_gets_no_basalt_claim(self):
        for props in (LLAMA_PROPS, None):
            rec, _, _, _ = run_handler(http_error(404, b'{"error":{"code":404}}'), props)
            self.assertEqual(rec["count_status"], "no_mechanism")
            self.assertNotIn("basalt", rec["count_reason"])
            self.assertIs(rec["reasoning_budget_enforced"], False)


class CountingFailed(unittest.TestCase):
    """The counter route exists (or might) but did not produce a count. Must not read as 'absent'."""

    FAILURES = {
        "connection refused": urllib.error.URLError(ConnectionRefusedError(111, "refused")),
        "http 500": http_error(500, b'{"error":"boom"}'),
        "http 400": http_error(400, b'{"error":"bad"}'),
        "timeout": socket.timeout("timed out"),
    }
    MALFORMED = {"bool": {"input_tokens": True}, "float": {"input_tokens": 12.0},
                 "string": {"input_tokens": "12"}, "negative": {"input_tokens": -1},
                 "missing": {}, "list": [12]}

    def check_failed(self, rec, sent, props_calls, label):
        self.assertEqual(rec["action"], "passthrough_no_count", label)
        self.assertEqual(rec["count_status"], "failed", label)
        self.assertTrue(rec["count_reason"].startswith("passthrough_no_count: counting failed: "), label)
        self.assertNotIn("no counting mechanism", rec["count_reason"], label)
        self.assertEqual(rec["count_reason"], "passthrough_no_count: counting failed: " + rec["count_failed"])
        self.assertIs(rec["reasoning_budget_enforced"], False, label)
        self.assertEqual(rec["count_precision"], "none", label)
        for k in NO_BUDGET_KEYS:
            self.assertNotIn(k, rec, (label, k))
        self.assertNotIn("reasoning_budget_tokens", sent, label)
        self.assertEqual(props_calls, [], label)            # a failure is never dressed up as basalt's gap

    def test_transport_and_server_errors_are_failures(self):
        for label, exc in self.FAILURES.items():
            rec, sent, _, pc = run_handler(exc, BASALT_PROPS)
            self.check_failed(rec, sent, pc, label)
            self.assertIn("input_tokens failed", rec["count_failed"], label)

    def test_malformed_counts_are_never_used(self):
        for label, out in self.MALFORMED.items():
            rec, sent, _, pc = run_handler(out, BASALT_PROPS)
            self.check_failed(rec, sent, pc, label)
            self.assertEqual(rec["count_failed"], "input_tokens returned no count", label)

    def test_legacy_plain_reason_still_classified_as_failure(self):
        # test_count_failure_forward.py stubs count_prompt_tokens with a plain string reason
        rec = qg.no_count_record("input_tokens failed: boom")
        self.assertEqual(rec["count_status"], "failed")
        self.assertEqual(rec["count_failed"], "input_tokens failed: boom")


class LabelNeverOverclaims(unittest.TestCase):
    """Across every outcome the precision label matches what actually produced the number."""

    def outcomes(self):
        yield "counted", run_handler({"input_tokens": 100})[0]
        yield "basalt-404", run_handler(http_error(404, BASALT_404_BODY), BASALT_PROPS)[0]
        yield "unknown-404", run_handler(http_error(404), None)[0]
        yield "500", run_handler(http_error(500), BASALT_PROPS)[0]
        yield "bool", run_handler({"input_tokens": True}, BASALT_PROPS)[0]

    def test_label_vocabulary_is_closed_and_tied_to_a_count(self):
        for label, rec in self.outcomes():
            self.assertIn(rec["count_precision"], ("none", qg.COUNT_PRECISION_UPSTREAM), label)
            has_count = "prompt_tokens" in rec
            self.assertEqual(rec["count_precision"] != "none", has_count, label)
            self.assertEqual(rec["reasoning_budget_enforced"], has_count, label)
            self.assertEqual(rec["count_status"] == "counted", has_count, label)

    def test_no_label_or_reason_asserts_exactness_it_does_not_have(self):
        # The upstream label names its source, not a guarantee the guard cannot check.
        self.assertNotIn("exact", qg.COUNT_PRECISION_UPSTREAM)
        for label, rec in self.outcomes():
            r = rec.get("count_reason", "")
            # "exact" may appear only negated or scoped, never as a claim about this request's count
            for phrase in ("count is exact", "exact count", "exactly"):
                self.assertNotIn(phrase, r, label)

    def test_no_count_record_cannot_carry_a_count(self):
        for why in (qg.NoCountMechanism("POST x -> HTTP 404"), "input_tokens failed: x"):
            rec = qg.no_count_record(why, BASALT_PROPS)
            self.assertEqual(set(rec) & set(NO_BUDGET_KEYS), set())
            self.assertIs(rec["reasoning_budget_enforced"], False)


class BasaltNote(unittest.TestCase):
    def test_none_for_non_basalt_props(self):
        for props in (None, {}, LLAMA_PROPS, {"basalt": "0.7.1"}, ["basalt"]):
            self.assertIsNone(qg.basalt_no_count_note(props), props)


if __name__ == "__main__":
    unittest.main()

class RejectedBudget(unittest.TestCase):
    """A request the guard refuses must not claim it enforced a budget upstream."""

    def test_reject_records_false_and_names_the_outcome(self):
        b = request_body()
        b["max_tokens"] = 32          # below the guard's minimum answer space -> 413
        sent_status = []
        with mock.patch.object(qg.Handler, "_send",
                               lambda self, code, payload: sent_status.append(code)):
            rec, sent, _, _ = run_handler({"input_tokens": 2310}, body=b, require_forward=False)
        self.assertEqual(sent_status, [413])
        self.assertEqual(rec["action"], "reject")
        self.assertIs(rec["reasoning_budget_enforced"], False)
        self.assertEqual(rec.get("budget_outcome"), "rejected_by_guard")
        self.assertEqual(sent, {}, "nothing is forwarded when the guard refuses")
