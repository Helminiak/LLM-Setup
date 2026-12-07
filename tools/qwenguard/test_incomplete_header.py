"""Regressions for the two findings left open after the first Codex review round.

Should-fix 8: the guard sent the upstream status line before inspecting the body, so a response it
had correctly judged truncated still reached the client as an unqualified HTTP 200. Non-streaming
bodies are buffered anyway, so the inspection is now moved *before* the status line and the verdict is
carried on `X-QG-Incomplete`. Streaming cannot do this (headers must precede the first byte) and that
asymmetry is deliberate.

Should-fix 10: a failing metrics write was swallowed entirely, losing the only record of an
incomplete verdict. It now falls back to stderr, and a metrics failure must never alter the
inference result.
"""
import http.server
import io
import json
import os
import sys
import threading
import unittest
import urllib.request

sys.path.insert(0, ".")
import qwenguard as qg


class _FakeUpstream(http.server.BaseHTTPRequestHandler):
    """Minimal upstream returning a body the guard should classify as truncated."""

    PAYLOAD = json.dumps({
        "choices": [{"finish_reason": "length", "message": {"content": "partial answer"}}],
        "usage": {"completion_tokens": 7},
    }).encode()

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(self.PAYLOAD)))
        self.end_headers()
        self.wfile.write(self.PAYLOAD)

    def log_message(self, *a):
        pass


class TestIncompleteHeaderReachesClient(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.up = http.server.HTTPServer(("127.0.0.1", 0), _FakeUpstream)
        up_port = cls.up.server_address[1]
        threading.Thread(target=cls.up.serve_forever, daemon=True).start()

        cls._saved_upstream = qg.UPSTREAM
        qg.UPSTREAM = "http://127.0.0.1:%d" % up_port
        cls.srv = qg.Server(("127.0.0.1", 0), qg.Handler)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        qg.UPSTREAM = cls._saved_upstream
        cls.srv.shutdown()
        cls.up.shutdown()

    def _post(self):
        body = json.dumps({"model": "x", "stream": False,
                           "messages": [{"role": "user", "content": "hi"}]}).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:%d/v1/chat/completions" % self.port, data=body,
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, dict(r.headers), r.read()

    def test_truncated_response_is_flagged_to_the_client(self):
        status, headers, _ = self._post()
        self.assertEqual(status, 200, "status is deliberately unchanged so clients keep working")
        flag = headers.get("X-QG-Incomplete")
        self.assertIsNotNone(flag, "the client must be able to see the truncation verdict")
        self.assertIn("length", flag.lower())

    def test_header_present_on_clean_responses_too(self):
        class Clean(_FakeUpstream):
            PAYLOAD = json.dumps({"choices": [{"finish_reason": "stop",
                                               "message": {"content": "complete"}}]}).encode()

        up = http.server.HTTPServer(("127.0.0.1", 0), Clean)
        threading.Thread(target=up.serve_forever, daemon=True).start()
        saved = qg.UPSTREAM
        qg.UPSTREAM = "http://127.0.0.1:%d" % up.server_address[1]
        try:
            _, headers, _ = self._post()
            self.assertEqual(headers.get("X-QG-Incomplete"), "false")
        finally:
            qg.UPSTREAM = saved
            up.shutdown()


class TestUnknownVerdictIsNotComplete(unittest.TestCase):
    """The blocker from review round 2: an uninspected body must not read as 'false' (complete)."""

    def _serve(self, payload):
        class Up(_FakeUpstream):
            PAYLOAD = payload

        up = http.server.HTTPServer(("127.0.0.1", 0), Up)
        threading.Thread(target=up.serve_forever, daemon=True).start()
        srv = qg.Server(("127.0.0.1", 0), qg.Handler)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        saved = qg.UPSTREAM
        qg.UPSTREAM = "http://127.0.0.1:%d" % up.server_address[1]
        try:
            body = json.dumps({"model": "x", "stream": False,
                               "messages": [{"role": "user", "content": "hi"}]}).encode()
            req = urllib.request.Request(
                "http://127.0.0.1:%d/v1/chat/completions" % port, data=body,
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return dict(r.headers)
        finally:
            qg.UPSTREAM = saved
            srv.shutdown()
            up.shutdown()

    def test_non_json_body_reports_unknown_not_false(self):
        headers = self._serve(b"this is not json")
        self.assertEqual(headers.get("X-QG-Incomplete"), "unknown",
                         "an unparseable body was never inspected; it must not claim completeness")

    def test_empty_body_reports_unknown_not_false(self):
        headers = self._serve(b"")
        self.assertEqual(headers.get("X-QG-Incomplete"), "unknown")

    def test_json_without_choices_reports_not_false(self):
        headers = self._serve(json.dumps({"ok": True}).encode())
        self.assertEqual(headers.get("X-QG-Incomplete"), "unknown")


class TestVerdictPrecedence(unittest.TestCase):
    """Review round 3: a clean choice must not mask an unjudged one."""

    def test_clean_first_choice_does_not_mask_unknown_second(self):
        fr, ct, inc, why, n = qg._scan_json({"choices": [
            {"finish_reason": "stop", "message": {"content": "complete answer"}},
            {"message": {"content": "no finish reason here"}},
        ]})
        self.assertIsNone(inc, "an unjudged choice must make the response 'unknown', not complete")

    def test_unrecognised_finish_reason_is_not_complete(self):
        fr, ct, inc, why, n = qg._scan_json({"choices": [
            {"finish_reason": "something_new", "message": {"content": "text"}},
        ]})
        self.assertIsNone(inc, "an unrecognised finish_reason must never report complete")

    def test_incomplete_beats_unknown(self):
        fr, ct, inc, why, n = qg._scan_json({"choices": [
            {"message": {"content": "x"}},
            {"finish_reason": "length", "message": {"content": "trunc"}},
        ]})
        self.assertTrue(inc, "definitive incompleteness outranks unknown")

    def test_all_choices_complete_reports_false(self):
        fr, ct, inc, why, n = qg._scan_json({"choices": [
            {"finish_reason": "stop", "message": {"content": "a"}},
            {"finish_reason": "stop", "message": {"content": "b"}},
        ]})
        self.assertFalse(inc)


class TestMetricsFailureIsAudible(unittest.TestCase):
    """Should-fix 10 — was `except Exception: pass`."""

    def test_unwritable_metrics_path_writes_to_stderr(self):
        saved_metrics = qg.METRICS
        qg.METRICS = "/proc/definitely/not/writable.jsonl"
        err = io.StringIO()
        saved_err = sys.stderr
        sys.stderr = err
        try:
            qg.log_record({"kind": "test", "action": "unit",
                           "incomplete": True, "incomplete_reason": "empty_final_content"})
        finally:
            sys.stderr = saved_err
            qg.METRICS = saved_metrics
        out = err.getvalue()
        self.assertIn("metrics write failed", out,
                      "a dropped metrics record must not be silent: %r" % out)
        self.assertIn("empty_final_content", out,
                      "the log must say WHAT was lost, not only that a write failed: %r" % out)



if __name__ == "__main__":
    unittest.main(verbosity=2)
