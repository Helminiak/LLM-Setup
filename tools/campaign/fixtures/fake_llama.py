#!/usr/bin/env python3
"""CPU-only llama.cpp HTTP stand-in for the runner's real systemd lifecycle test.

Accept the runner's llama.cpp argv without opening a model, allocating a GPU, or using scratch
fixtures. Deliberately wrong answers are still graded; reasoning exercises the estimate fallback.
"""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.send_json({"status": "ok"})
        elif self.path == "/props":
            self.send_json({"model_alias": self.server.alias,
                            "default_generation_settings": {"n_ctx": self.server.ctx}})
        else:
            self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_json({"error": "not found"}, 404)
            return
        json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        self.send_json({
            "choices": [{"message": {"content": "```python\nclass Ledger:\n    pass\n```",
                                      "reasoning_content": "A deterministic CPU-only fixture answer."},
                         "finish_reason": "stop"}],
            "usage": {"completion_tokens": 16},
            "timings": {"prompt_ms": 1.0, "prompt_per_second": 1000.0,
                        "predicted_per_second": 100.0},
        })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--alias", default="fake-lifecycle")
    parser.add_argument("--ctx-size", type=int, default=262144)
    args, _ = parser.parse_known_args()
    with ThreadingHTTPServer((args.host, args.port), Handler) as server:
        server.alias, server.ctx = args.alias, args.ctx_size
        server.serve_forever()


if __name__ == "__main__":
    main()
