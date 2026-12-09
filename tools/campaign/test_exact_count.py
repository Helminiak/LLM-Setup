#!/usr/bin/env python3
"""Failure-mode tests for exact_count. The success path is verified against the live engines separately;
these pin that a broken engine degrades to an explicit exception, never to a silent wrong number."""
import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import exact_count as ec  # noqa: E402


class Stub(BaseHTTPRequestHandler):
    """Answers /apply-template and /tokenize differently, like a real engine does."""

    prompt = "hello"
    tokens = [1, 2, 3]

    def do_POST(self):  # noqa: N802
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.path.endswith("/apply-template"):
            body = {"prompt": Stub.prompt}
        elif self.path.endswith("/tokenize"):
            body = {"tokens": Stub.tokens}
        else:
            body = {}
        payload = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        pass


def serve(**kw):
    for k, v in kw.items():
        setattr(Stub, k, v)
    srv = HTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


class ExactCountDegradesExplicitly(unittest.TestCase):
    def test_unreachable_engine_raises(self):
        with self.assertRaises(ec.CountUnavailable):
            ec.exact_prompt_tokens("http://127.0.0.1:9", [{"role": "user", "content": "x"}], timeout=2)

    def test_missing_prompt_raises(self):
        srv, base = serve(prompt="", tokens=[])
        try:
            with self.assertRaises(ec.CountUnavailable):
                ec.exact_prompt_tokens(base, [{"role": "user", "content": "x"}], timeout=3)
        finally:
            srv.shutdown()

    def test_empty_tokens_raises(self):
        srv, base = serve(prompt="hello", tokens=[])
        try:
            with self.assertRaises(ec.CountUnavailable):
                ec.exact_prompt_tokens(base, [{"role": "user", "content": "x"}], timeout=3)
        finally:
            srv.shutdown()

    def test_happy_path_counts_the_token_list(self):
        srv, base = serve(prompt="hello", tokens=[1, 2, 3])
        try:
            # /apply-template returns the prompt, /tokenize returns three tokens: the count must be
            # len(tokens), not a guess derived from the prompt string.
            self.assertEqual(ec.exact_prompt_tokens(base, [{"role": "user", "content": "x"}], timeout=3), 3)
        finally:
            srv.shutdown()


if __name__ == "__main__":
    unittest.main(verbosity=2)
