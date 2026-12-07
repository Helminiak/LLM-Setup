"""Request-path robustness: a bad or hostile Content-Length must not crash or exhaust the guard.

The guard sits in front of every inference request, so an exception here is a fleet outage, not a
failed request. These tests exercise the handler's header handling directly without needing an
upstream server.
"""
import io
import os
import socket
import sys
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, ".")
import qwenguard as qg


class TestContentLengthHandling(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A guard pointed at a port with nothing listening: any accepted request will fail
        # upstream, but header validation happens first, which is what we are testing.
        # QG_UPSTREAM is read at import, so setting the env var here has no effect: patch the
        # module constant, otherwise the missing-Content-Length case reaches the live lane.
        cls._saved_upstream = qg.UPSTREAM
        qg.UPSTREAM = "http://127.0.0.1:59999"
        cls.srv = qg.Server(("127.0.0.1", 0), qg.Handler)
        cls.port = cls.srv.server_address[1]
        import threading
        cls.t = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.t.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        qg.UPSTREAM = cls._saved_upstream

    def _raw_post(self, headers, body=b""):
        s = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        req = b"POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\n"
        for k, v in headers.items():
            req += f"{k}: {v}\r\n".encode()
        req += b"\r\n" + body
        s.sendall(req)
        data = s.recv(4096)
        s.close()
        return data.split(b"\r\n", 1)[0].decode("latin-1")

    def test_malformed_content_length_is_rejected_not_crashed(self):
        status = self._raw_post({"Content-Length": "not-a-number"})
        self.assertIn("411", status, status)

    def test_negative_content_length_rejected(self):
        status = self._raw_post({"Content-Length": "-5"})
        self.assertIn("411", status, status)

    def test_oversized_body_rejected_before_reading(self):
        huge = qg.MAX_BODY_BYTES + 1024
        status = self._raw_post({"Content-Length": str(huge)})
        self.assertIn("413", status, status)

    def test_missing_content_length_is_treated_as_empty(self):
        # No crash; the request goes upstream (and fails there), which is fine.
        status = self._raw_post({})
        self.assertNotIn("500", status, status)
