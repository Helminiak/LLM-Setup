#!/usr/bin/env python3
"""Bounded ten-minute API smoke test with host/GPU/NVMe telemetry."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import threading
import time
import urllib.error
import urllib.request


MODEL = "deepseek-v41-flash-tandem"


def request_json(url: str, body: dict | None = None, timeout: float = 30.0):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="GET" if body is None else "POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw = response.read()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw.decode(errors="replace")


def read_int(path: str):
    try:
        return int(Path(path).read_text().strip())
    except (OSError, ValueError):
        return None


class Telemetry:
    def __init__(self):
        self.samples: list[dict] = []
        self.stop_event = threading.Event()
        self.started = time.monotonic()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        self.thread.join(timeout=10)

    def _run(self):
        while not self.stop_event.is_set():
            sample = {"seconds": time.monotonic() - self.started}
            try:
                done = subprocess.run(
                    [
                        "nvidia-smi",
                        "--query-gpu=index,utilization.gpu,memory.used,power.draw,temperature.gpu,clocks.sm",
                        "--format=csv,noheader,nounits",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                sample["gpu_csv"] = done.stdout.strip()
            except (OSError, subprocess.SubprocessError) as exc:
                sample["gpu_error"] = str(exc)
            try:
                mem = {}
                for line in Path("/proc/meminfo").read_text().splitlines():
                    key, value = line.split(":", 1)
                    if key in {"MemTotal", "MemAvailable", "MemFree", "Cached", "SwapTotal", "SwapFree"}:
                        mem[key] = int(value.split()[0]) * 1024
                sample["memory"] = mem
            except (OSError, ValueError):
                pass
            try:
                fields = Path("/sys/block/nvme0n1/stat").read_text().split()
                sample["nvme0_read_sectors"] = int(fields[2])
                sample["nvme0_write_sectors"] = int(fields[6])
            except (OSError, ValueError, IndexError):
                pass
            try:
                cpu = Path("/proc/stat").read_text().splitlines()[0].split()[1:]
                sample["cpu_jiffies"] = [int(value) for value in cpu]
            except (OSError, ValueError, IndexError):
                pass
            temperatures = {}
            for path in Path("/sys/class/hwmon").glob("hwmon*/temp*_input"):
                value = read_int(str(path))
                if value is not None:
                    temperatures[str(path)] = value / 1000.0
            sample["host_temperatures_c"] = temperatures
            sample["cpu_package_energy_uj"] = read_int(
                "/sys/class/powercap/intel-rapl:0/energy_uj"
            )
            self.samples.append(sample)
            self.stop_event.wait(1.0)


def stream_completion(base: str, body: dict, timeout: float, deadline: float):
    body = dict(body)
    body["stream"] = True
    body["stream_options"] = {"include_usage": True}
    started = time.monotonic()
    effective_timeout = max(1.0, min(timeout, deadline - started))
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    content: list[str] = []
    reasoning: list[str] = []
    tool_calls: list[dict] = []
    usage = None
    timings = None
    first_token = None
    with urllib.request.urlopen(req, timeout=effective_timeout) as response:
        for raw in response:
            line = raw.decode(errors="replace").strip()
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                break
            chunk = json.loads(payload)
            if chunk.get("usage"):
                usage = chunk["usage"]
            if chunk.get("timings"):
                timings = chunk["timings"]
            choices = chunk.get("choices") or []
            delta = choices[0].get("delta", {}) if choices else {}
            c = delta.get("content") or ""
            r = delta.get("reasoning_content") or ""
            tc = delta.get("tool_calls") or []
            if first_token is None and (c or r or tc):
                first_token = time.monotonic() - started
            content.append(c)
            reasoning.append(r)
            tool_calls.extend(tc)
    elapsed = time.monotonic() - started
    return {
        "elapsed_seconds": elapsed,
        "time_to_first_token_seconds": first_token,
        "content": "".join(content),
        "reasoning_content": "".join(reasoning),
        "tool_calls": tool_calls,
        "usage": usage,
        "timings": timings,
    }


def base_body(prompt: str, max_tokens: int = 128, thinking: bool = False):
    return {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "seed": 42,
        "max_tokens": max_tokens,
        "reasoning_effort": "75",
        "chat_template_kwargs": {"enable_thinking": thinking},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8080")
    parser.add_argument("--output", required=True)
    parser.add_argument("--seconds", type=int, default=600)
    args = parser.parse_args()
    if not 300 <= args.seconds <= 900:
        parser.error("--seconds must be between 300 and 900")

    start_wall = time.time()
    start = time.monotonic()
    deadline = start + args.seconds
    result = {
        "schema_version": 1,
        "model": MODEL,
        "started_unix": start_wall,
        "window_seconds": args.seconds,
        "tests": [],
        "scope": "preliminary 8K smoke; not production or long-context qualification",
    }
    telemetry = Telemetry()
    telemetry.start()

    tests = [
        ("basic", base_body("Reply with exactly TANDEM_OK.", 32), lambda x: "TANDEM_OK" in x["content"]),
        ("math", base_body("Compute 37*48-19. Give the integer and one brief check.", 192, True), lambda x: "1757" in x["content"]),
        (
            "engineering",
            base_body(
                "An MoE cache misses a router-selected expert. State the fidelity-preserving action and whether cache residency may change routing.",
                768,
                True,
            ),
            lambda x: "retriev" in x["content"].lower() and "routing" in x["content"].lower(),
        ),
        (
            "coding",
            base_body("Write a correct Python is_prime(n) function. Return only one code block.", 1024, True),
            lambda x: "def is_prime" in x["content"] and any(
                bound in x["content"] for bound in ("sqrt", "** 0.5", "i * i", "i*i")
            ),
        ),
        (
            "structured_json",
            {
                **base_body("Return status=ok and value=1757 as JSON.", 96),
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "smoke",
                        "strict": True,
                        "schema": {
                            "type": "object",
                            "properties": {"status": {"type": "string"}, "value": {"type": "integer"}},
                            "required": ["status", "value"],
                            "additionalProperties": False,
                        },
                    },
                },
            },
            lambda x: json.loads(x["content"]) == {"status": "ok", "value": 1757},
        ),
        (
            "tool_calling",
            {
                **base_body("Call get_temperature for Boston. Do not answer from memory.", 192, True),
                "tools": [
                    {
                        "type": "function",
                        "function": {
                            "name": "get_temperature",
                            "description": "Read the current temperature for a city.",
                            "parameters": {
                                "type": "object",
                                "properties": {"city": {"type": "string"}},
                                "required": ["city"],
                            },
                        },
                    }
                ],
                "tool_choice": "auto",
            },
            lambda x: bool(x["tool_calls"]) or "get_temperature" in x["content"],
        ),
        (
            "short_retrieval",
            base_body("Remember key RAVEN-314159. After this sentence, output only that key: the key is RAVEN-314159.", 48),
            lambda x: "RAVEN-314159" in x["content"],
        ),
        (
            "sustained_generation",
            base_body("Give exactly 20 numbered, distinct failure checks for an accuracy-first MoE deployment.", 768, False),
            lambda x: sum(1 for line in x["content"].splitlines() if line.lstrip().startswith(tuple(f"{i}." for i in range(1, 21)))) >= 15,
        ),
        ("cache_repeat", base_body("Reply with exactly TANDEM_OK.", 32), lambda x: "TANDEM_OK" in x["content"]),
    ]

    try:
        for name, body, validator in tests:
            if time.monotonic() >= deadline - 60:
                result["tests"].append({"name": name, "status": "NOT_RUN", "reason": "window exhausted"})
                continue
            record = {"name": name}
            try:
                response = stream_completion(args.base, body, 150.0, deadline)
                record["response"] = response
                try:
                    passed = bool(validator(response))
                except Exception as exc:  # validation evidence, not a harness crash
                    passed = False
                    record["validation_error"] = str(exc)
                record["status"] = "PASS" if passed else "FAIL"
            except Exception as exc:
                record["status"] = "ERROR"
                record["error"] = str(exc)
                if isinstance(exc, urllib.error.HTTPError):
                    record["error_body"] = exc.read().decode(errors="replace")[:4000]
            result["tests"].append(record)

        hermes_record = {"name": "hermes_tool_calling"}
        if time.monotonic() < deadline - 90:
            try:
                budget = int(max(30, min(120, deadline - time.monotonic() - 15)))
                command = [
                    "hermes", "chat", "--provider", "custom",
                    "--base-url", args.base + "/v1", "--api-key", "local-smoke",
                    "--model", MODEL, "--reasoning", "high", "--toolsets", "terminal",
                    "--max-turns", "3", "--ignore-rules", "--oneshot",
                    "--format", "stream-json", "--query",
                    "Use the terminal tool to read /home/joe/.local/state/tandem-5090fe/hermes-nonce.txt, then reply with only its exact contents.",
                ]
                done = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=budget + 15,
                    check=False,
                )
                combined = done.stdout + "\n" + done.stderr
                hermes_record.update({
                    "exit_code": done.returncode,
                    "output": combined[-20000:],
                    "status": "PASS" if done.returncode == 0 and "TANDEM-HERMES-9F7C2A61-6D84-4B53-A190-31E8C57D42AF" in combined and "tool" in combined.lower() else "FAIL",
                })
            except Exception as exc:
                hermes_record.update({"status": "ERROR", "error": str(exc)})
        else:
            hermes_record.update({"status": "NOT_RUN", "reason": "window exhausted"})
        result["tests"].append(hermes_record)

        sustained = {"name": "sustained_window", "rounds": []}
        sustained_errors = 0
        while time.monotonic() < deadline - 180:
            round_index = len(sustained["rounds"]) + 1
            try:
                response = stream_completion(
                    args.base,
                    base_body(
                        f"Stability round {round_index}: give one concise, distinct MoE deployment sanity check.",
                        96,
                        False,
                    ),
                    90.0,
                    deadline,
                )
                sustained["rounds"].append({
                    "round": round_index,
                    "elapsed_seconds": response["elapsed_seconds"],
                    "time_to_first_token_seconds": response["time_to_first_token_seconds"],
                    "content": response["content"][:1000],
                    "usage": response["usage"],
                    "timings": response["timings"],
                })
                if not response["content"].strip():
                    sustained_errors += 1
            except Exception as exc:
                sustained_errors += 1
                sustained["rounds"].append({"round": round_index, "error": str(exc)})
            if time.monotonic() < deadline - 180:
                time.sleep(min(5.0, max(0.0, deadline - 180 - time.monotonic())))
        sustained["errors"] = sustained_errors
        sustained["status"] = "PASS" if len(sustained["rounds"]) >= 3 and sustained_errors == 0 else "FAIL"
        result["tests"].append(sustained)

        lifecycle = {"name": "llama_swap_lifecycle"}
        try:
            before = request_json(args.base + "/running", timeout=10)
            request_json(args.base + "/api/models/unload/" + MODEL, {}, timeout=150)
            unloaded_at = time.monotonic()
            unloaded = False
            while time.monotonic() < min(deadline - 45, unloaded_at + 120):
                running = request_json(args.base + "/running", timeout=10)
                if MODEL not in json.dumps(running):
                    unloaded = True
                    break
                time.sleep(1)
            lifecycle.update({"before": before, "unloaded": unloaded, "unload_seconds": time.monotonic() - unloaded_at})
            if unloaded and time.monotonic() < deadline - 45:
                reload_response = stream_completion(
                    args.base,
                    base_body("Reply with exactly RELOAD_OK.", 32),
                    max(1.0, deadline - time.monotonic()),
                    deadline,
                )
                lifecycle["reload_response"] = reload_response
                lifecycle["reloaded"] = "RELOAD_OK" in reload_response["content"]
                request_json(args.base + "/api/models/unload/" + MODEL, {}, timeout=150)
                final_started = time.monotonic()
                final_unloaded = False
                while time.monotonic() < min(deadline, final_started + 120):
                    running = request_json(args.base + "/running", timeout=10)
                    if MODEL not in json.dumps(running):
                        final_unloaded = True
                        break
                    time.sleep(1)
                lifecycle["final_unloaded"] = final_unloaded
            else:
                lifecycle["reloaded"] = False
                lifecycle["reload_reason"] = "unload failed or insufficient window"
            lifecycle["status"] = "PASS" if lifecycle.get("unloaded") and lifecycle.get("reloaded") and lifecycle.get("final_unloaded") else "FAIL"
        except Exception as exc:
            lifecycle["status"] = "ERROR"
            lifecycle["error"] = str(exc)
        result["tests"].append(lifecycle)
        while time.monotonic() < deadline:
            time.sleep(min(1.0, deadline - time.monotonic()))
    finally:
        telemetry.stop()
        result["telemetry"] = telemetry.samples
        result["elapsed_seconds"] = time.monotonic() - start
        result["finished_unix"] = time.time()
        result["expert_omission_counter"] = "not exposed by tandem.cpp v0.5.2"
        result["expert_substitution_counter"] = "not exposed by tandem.cpp v0.5.2"
        try:
            since = f"@{int(start_wall) - 30}"
            journal = subprocess.run(
                ["journalctl", "--user-unit", "llama-swap.service", "--since", since, "--no-pager", "-o", "cat"],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            ).stdout
            needles = ("moe", "cache", "arena", "tandem", "ready", "tok/s", "error", "warn")
            lines = [line for line in journal.splitlines() if any(word in line.lower() for word in needles)]
            result["backend_log_excerpt"] = lines[-500:]
        except (OSError, subprocess.SubprocessError) as exc:
            result["backend_log_error"] = str(exc)
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(json.dumps(result, indent=2) + "\n")

    statuses = {test["name"]: test["status"] for test in result["tests"]}
    print(json.dumps({"elapsed_seconds": result["elapsed_seconds"], "statuses": statuses}, indent=2))
    raise SystemExit(0 if all(v == "PASS" for v in statuses.values()) else 1)


if __name__ == "__main__":
    main()
