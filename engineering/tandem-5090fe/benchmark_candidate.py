#!/usr/bin/env python3
"""Small identical-workload benchmark for bounded tandem configuration trials."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import time

from smoke_test import MODEL, Telemetry, base_body, stream_completion


PROMPTS = (
    ("math", "Compute 37*48-19. Give the integer and one brief check.", 128, True),
    (
        "engineering",
        "Explain in four concise bullets how an exact MoE runtime must handle a router-selected expert cache miss.",
        192,
        True,
    ),
    ("coding", "Write a correct Python is_prime(n) function. Return only one code block.", 256, True),
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--timeout", type=int, default=900)
    args = parser.parse_args()
    if not 1 <= args.rounds <= 3:
        parser.error("--rounds must be 1..3")

    started = time.monotonic()
    deadline = started + args.timeout
    telemetry = Telemetry()
    telemetry.start()
    records = []
    try:
        for round_index in range(args.rounds):
            for name, prompt, max_tokens, thinking in PROMPTS:
                response = stream_completion(
                    args.base,
                    base_body(prompt, max_tokens, thinking),
                    min(300, deadline - time.monotonic()),
                    deadline,
                )
                records.append({"round": round_index + 1, "name": name, "response": response})
    finally:
        telemetry.stop()

    generation_rates = []
    prefill_rates = []
    for record in records:
        timings = record["response"].get("timings") or {}
        for key in ("predicted_per_second", "tokens_per_second"):
            if timings.get(key) is not None:
                generation_rates.append(float(timings[key]))
                break
        for key in ("prompt_per_second", "prompt_tokens_per_second"):
            if timings.get(key) is not None:
                prefill_rates.append(float(timings[key]))
                break
    document = {
        "schema_version": 1,
        "candidate": args.candidate,
        "model": MODEL,
        "rounds": args.rounds,
        "elapsed_seconds": time.monotonic() - started,
        "generation_tokens_per_second_mean": statistics.fmean(generation_rates) if generation_rates else None,
        "prefill_tokens_per_second_mean": statistics.fmean(prefill_rates) if prefill_rates else None,
        "records": records,
        "telemetry": telemetry.samples,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(document, indent=2) + "\n")
    print(json.dumps({key: document[key] for key in (
        "candidate", "elapsed_seconds", "generation_tokens_per_second_mean", "prefill_tokens_per_second_mean"
    )}, indent=2))


if __name__ == "__main__":
    main()
