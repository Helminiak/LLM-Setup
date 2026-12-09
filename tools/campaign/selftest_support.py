"""Checkout-relative paths and disposable inputs for CPU-only campaign selftests."""
import hashlib
import os
from pathlib import Path
import tempfile
import threading
from http.server import ThreadingHTTPServer

ROOT = Path(os.environ.get("CAMPAIGN_ROOT") or Path(__file__).resolve().parents[2]).resolve()
TOOLS = ROOT / "tools/campaign"
ENG = ROOT / "results/dual-gpu-ab-2026-12-07/eng"


class Harness:
    """Keep artifacts, specs, results and grading workspaces private to one invocation."""

    def __enter__(self):
        self.temp = tempfile.TemporaryDirectory(prefix="campaign-selftest-",
                                                dir=os.environ.get("CAMPAIGN_SELFTEST_TMPDIR", "/tmp"))
        self.path = Path(self.temp.name)
        self.servers = []
        self.state = self.path / "experiments"
        self.state.mkdir()
        self.runs = self.path / "runs"
        self.env = dict(os.environ, CAMPAIGN_ROOT=str(ROOT), CAMPAIGN_STATE=str(self.state),
                        CAMPAIGN_RUNS=str(self.runs), CAMPAIGN_WORKDIR=str(self.path / "work"))
        # These bytes are hashed by the real preflight. No model or hash sidecar is accessed.
        artifact = self.path / "artifact.bin"
        artifact.write_bytes(b"CPU-only campaign selftest artifact\n")
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        self.artifacts = {k: str(artifact) for k in ("model", "ple", "mmproj")}
        self.artifacts["artifacts"] = {k: digest for k in ("model", "ple", "mmproj")}
        return self

    def serve(self, port, handler):
        server = ThreadingHTTPServer(("127.0.0.1", port), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.servers.append(server)
        return server

    def __exit__(self, *exc):
        for server in reversed(self.servers):
            server.shutdown()
            server.server_close()
        self.temp.cleanup()
