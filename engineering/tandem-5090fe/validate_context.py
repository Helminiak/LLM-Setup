#!/usr/bin/env python3
"""Progressively verify accepted prompt sizes for the 256K candidate profile."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import time
import urllib.request


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8080")
    parser.add_argument("--model", default="deepseek-v41-flash-tandem-256k")
    parser.add_argument("--configured-context", type=int, default=262144)
    parser.add_argument("--output", required=True)
    parser.add_argument("--targets", default="7000,30000,60000,120000,240000")
    parser.add_argument("--timeout", type=int, default=7200)
    args = parser.parse_args()
    targets = [int(value) for value in args.targets.split(",")]
    if not targets or targets != sorted(targets) or targets[-1] > 250000:
        parser.error("targets must be ascending and no greater than 250000")

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    document = {
        "schema_version": 1,
        "model": args.model,
        "configured_context": args.configured_context,
        "targets_repeated_words": targets,
        "results": [],
        "qualification_scope": "prompt acceptance and one-token decode; not comprehensive long-context quality",
    }
    for target in targets:
        if time.monotonic() - started >= args.timeout:
            document["results"].append({"target": target, "status": "NOT_RUN", "reason": "time budget exhausted"})
            break
        prompt = "CTXSTART " + ("x " * target) + "CTXEND. Reply with OK."
        body = {
            "model": args.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
            "max_tokens": 1,
            "stream": False,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        case_started = time.monotonic()
        request = urllib.request.Request(
            args.base + "/v1/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        record = {"target": target}
        try:
            remaining = max(60, int(args.timeout - (time.monotonic() - started)))
            with urllib.request.urlopen(request, timeout=remaining) as response:
                result = json.loads(response.read())
            usage = result.get("usage") or {}
            record.update({
                "status": "PASS",
                "elapsed_seconds": time.monotonic() - case_started,
                "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": usage.get("completion_tokens"),
                "timings": result.get("timings"),
            })
        except Exception as exc:
            record.update({"status": "FAIL", "elapsed_seconds": time.monotonic() - case_started, "error": str(exc)})
        document["results"].append(record)
        document["elapsed_seconds"] = time.monotonic() - started
        output.write_text(json.dumps(document, indent=2) + "\n")
        print(json.dumps(record), flush=True)
        if record["status"] != "PASS":
            break

    document["elapsed_seconds"] = time.monotonic() - started
    output.write_text(json.dumps(document, indent=2) + "\n")
    raise SystemExit(0 if document["results"] and all(r["status"] == "PASS" for r in document["results"]) else 1)


if __name__ == "__main__":
    main()
