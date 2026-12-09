#!/usr/bin/env python3
"""Build fresh inputs and run the real runner/graders with only HTTP mocked.

Supplemental proof for sandboxes without sockets; this does not qualify HTTP or
systemd. All artifacts, the authority fixture and result files are disposable.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch


def main():
    root = Path(os.environ.get("CAMPAIGN_ROOT") or Path(__file__).resolve().parents[2]).resolve()
    tools = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="campaign-portability-") as tmp:
        tmp = Path(tmp)
        guard = tmp / "guard.sh"
        guard.write_text("#!/bin/sh\nexit 0\n")
        guard.chmod(0o700)
        artifact = tmp / "artifact.bin"
        artifact.write_bytes(b"CPU portability fixture\n")
        env = dict(CAMPAIGN_ROOT=str(root), CAMPAIGN_SPECS=str(tmp / "specs"),
                   CAMPAIGN_SUITE_OUT=str(tmp / "suite.jsonl"),
                   CAMPAIGN_MODELS=str(tmp), CAMPAIGN_BINARY="/bin/true",
                   CAMPAIGN_GUARD=str(guard), CAMPAIGN_LOCK=str(tmp / "qualification.lock"),
                   CAMPAIGN_STATE=str(tmp / "results"), CAMPAIGN_RUNS=str(tmp / "runs"),
                   CAMPAIGN_WORKDIR=str(tmp / "work"))
        with patch.dict(os.environ, env):
            for builder in ("build_suite.py", "build_specs.py"):
                subprocess.run([sys.executable, str(tools / builder)], cwd=tmp,
                               check=True, capture_output=True, text=True)
            for file in (tmp / "specs").glob("*.json"):
                spec = json.loads(file.read_text())
                for key in ("binary", "model", "ple", "mmproj", "suite"):
                    assert not os.path.isabs(spec[key]), (file, key, spec[key])
                if spec.get("adapter"):
                    assert not os.path.isabs(spec["adapter"]["path"])
            print("PASS: generated specs carry no absolute deployment paths")

            import runner
            from selftest_concurrency import answer

            spec = json.loads((tmp / "specs/exp-00-baseline.json").read_text())
            spec.update(id="portability-roundtrip", mode="request", suite="${CAMPAIGN_SUITE_OUT}")
            for key in ("model", "ple", "mmproj"):
                spec[key] = "${CAMPAIGN_MODELS}/artifact.bin"
                spec["artifacts"][key] = hashlib.sha256(artifact.read_bytes()).hexdigest()
            sp = tmp / "roundtrip.json"
            sp.write_text(json.dumps(spec))

            def http(url, payload=None, **kwargs):
                if payload is None:
                    return {"model_alias": "stub", "default_generation_settings": {"n_ctx": 262144}}
                text, finish = answer(payload["messages"][0]["content"], True)
                return {"choices": [{"message": {"content": text}, "finish_reason": finish}],
                        "usage": {"completion_tokens": len(text.split())}}

            argv = [str(tools / "runner.py"), "--spec", str(sp), "--repeats", "1",
                    "--endpoint", "http://127.0.0.1:19100"]
            with patch.object(sys, "argv", argv), patch.object(runner, "http_json", http):
                assert runner.main() == 0
            result = json.loads(next((tmp / "results").glob("*.json")).read_text())
            assert result["summary"]["accepted"] == 6, result["summary"]
            assert result["summary"]["infra_invalid"] == 0
            assert all(row["grader_status"] == "verified" for row in result["rows"])
            print("PASS: build_suite -> runner.main -> six real canonical graders, 6/6 accepted")

            def refused(cmd):
                out = runner.grade({"cmd": cmd}, text="raise RuntimeError('must not execute')")
                assert out["outcome"] == "infra_invalid" and out["accepted"] is None, out

            # A foreign grader and a canonical but unpinned file must never yield rejection.
            refused(f'python3 "{tmp}/foreign.py" .')
            with tempfile.NamedTemporaryFile(dir=tools / "checks", suffix=".py") as unpinned:
                refused(f'python3 "{unpinned.name}" .')
            with patch.dict(os.environ, {"CAMPAIGN_CHECKS": str(tmp)}):
                refused('python3 "${CAMPAIGN_CHECKS}/eng05_grade.py" .')
            print("PASS: foreign/unpinned/overridden graders -> infra_invalid, accepted=null")
            # A pinned suite copied without its Git authority is still untrusted.
            copy = tmp / "unanchored"
            copied_tools = copy / "tools/campaign"
            copied_tools.mkdir(parents=True)
            for name in ("runner.py", "checkrun.py", "paths.py"):
                shutil.copy2(tools / name, copied_tools / name)
            shutil.copytree(tools / "checks", copied_tools / "checks")
            eng = Path("results/dual-gpu-ab-2026-12-07/eng")
            shutil.copytree(root / eng / "ENG05/hidden", copy / eng / "ENG05/hidden")
            shutil.copy2(root / eng / "HIDDEN-SUITES.sha256", copy / eng / "HIDDEN-SUITES.sha256")
            code = ('import runner; o=runner.grade({"cmd": '
                    '\'python3 "${CAMPAIGN_CHECKS}/eng05_grade.py" .\'}, text="pass"); '
                    'assert o["outcome"] == "infra_invalid" and o["accepted"] is None, o')
            subprocess.run([sys.executable, "-c", code], cwd=copied_tools,
                           env=dict(os.environ, CAMPAIGN_ROOT=str(copy)), check=True)
            print("PASS: unauthenticated hidden manifest -> infra_invalid, accepted=null")
            for name in ("real-03", "real-04", "real-eng"):
                for task in map(json.loads, (root / f"tools/campaign/suites/{name}.jsonl").read_text().splitlines()):
                    assert runner.suite_preflight(task["check"])[0], task["id"]
            print("PASS: every REAL suite command authenticates its canonical grader and hidden suite")
    return 0


if __name__ == "__main__":
    sys.exit(main())
