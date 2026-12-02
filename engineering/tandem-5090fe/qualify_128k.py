#!/usr/bin/env python3
"""Score the same deterministic fixtures against an already-running 128K backend."""

import argparse
import ast
import hashlib
import importlib.util
import ipaddress
import json
from pathlib import Path
import secrets
import time
from urllib.parse import urlsplit

from context_ladder import content
from hermes_context_probe import vision_smoke
from smoke_test import Telemetry, request_json


CONTEXT_TOKENS = 131072
P7_RUNNER = Path.home() / ".local/state/inference-research/p7-19-2026-11-11/p7_runner.py"
P7_TASKS = {"05_pack_batches", "10_dependency_closure"}
CHAT_SETTINGS = {
    "temperature": 0,
    "cache_prompt": False,
    "chat_template_kwargs": {"enable_thinking": False},
}
SHORT_CASES = (
    (
        "engineering_tolerance",
        "An ADC channel passes when its corrected reading is in the inclusive interval "
        "993 through 1007 millivolts. Add exactly 1 mV to each raw reading. "
        "Raw readings in mV are A=991, B=992, C=1006, D=1007. "
        "Compute the largest absolute error from 1000 mV over all corrected readings. "
        'Return only JSON with keys "accepted" (array of channel IDs in alphabetical order) '
        'and "max_abs_error_mv" (integer).',
        {"accepted": ["B", "C"], "max_abs_error_mv": 8},
    ),
    (
        "coding_half_open_overlap",
        "Python variables a_start, a_end, b_start and b_end are integer bounds, with "
        "a_start <= a_end and b_start <= b_end. Write one expression for the number of integers "
        "in both half-open ranges [a_start, a_end) and [b_start, b_end). "
        "Use exactly one min call, then subtract a single max call on the two starts, "
        "and clamp that difference to zero with another max call (zero first). "
        "Pass bounds to each call in range A then range B order. "
        'Return only JSON with one string key "expression".',
        {"expression": "max(0, min(a_end, b_end) - max(a_start, b_start))"},
    ),
    (
        "reasoning_dependency_graph",
        "Five independent processors are available. Tasks can start as soon as all their "
        "predecessors finish, and tasks without predecessors start at time 0. "
        "Durations are A=4, B=7, C=3, D=2, E=5. C depends on A. D depends on both B and C. "
        "E depends only on C. Compute the earliest finish time for D as well as the time "
        'when all tasks have finished. Return only JSON with integer keys "D_finish" and "all_finish".',
        {"D_finish": 9, "all_finish": 12},
    ),
)


def tool_round_trip(base, model, timeout):
    """Give the model a single synthetic tool whose result it cannot guess."""
    request = {
        **CHAT_SETTINGS,
        "model": model,
        "messages": [{
            "role": "user",
            "content": "Call lookup_fixture once with serial 42. Then reply with only the value returned.",
        }],
        "tools": [{
            "type": "function",
            "function": {
                "name": "lookup_fixture",
                "description": "Read the identifier stored for the supplied serial",
                "parameters": {
                    "type": "object",
                    "properties": {"serial": {"type": "integer"}},
                    "required": ["serial"],
                    "additionalProperties": False,
                },
            },
        }],
        "max_tokens": 128,
    }
    evidence = {"name": "grounded_tool_round_trip", "status": "FAIL"}
    try:
        first = request_json(base + "/v1/chat/completions", request, timeout=timeout)
        calls = first["choices"][0]["message"].get("tool_calls") or []
        evidence["tool_call_count"] = len(calls)
        if len(calls) != 1:
            return evidence
        call = calls[0]
        function = call["function"]
        evidence["fixture_lookup"] = function["name"] == "lookup_fixture" and (
            json.loads(function["arguments"]) == {"serial": 42}
        )
        if not evidence["fixture_lookup"]:
            return evidence
        result = "FIXTURE-" + secrets.token_hex(8)
        request["messages"].extend([
            {"role": "assistant", "content": None, "tool_calls": [call]},
            {"role": "tool", "tool_call_id": call["id"], "content": result},
        ])
        request["tool_choice"] = "none"
        final = request_json(base + "/v1/chat/completions", request, timeout=timeout)
        choice = final["choices"][0]
        evidence["exact_tool_result"] = (
            choice["finish_reason"] == "stop" and choice["message"]["content"].strip() == result
        )
        evidence["status"] = "PASS" if evidence["exact_tool_result"] else "FAIL"
    except (OSError, ValueError, AttributeError, KeyError, IndexError, TypeError) as exc:
        evidence["error"] = str(exc)
    return evidence


def frozen_coding_cases(base, model, output):
    """Use the existing pinned P7 fixtures and isolated candidate interpreter."""
    spec = importlib.util.spec_from_file_location("commissioning_p7_runner", P7_RUNNER)
    p7 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(p7)
    tasks, _, reference, p4_references, *_ = p7.check_suite_and_p4(P7_TASKS, suite_v1=True)
    p7.sandbox_smoke()
    for task in tasks["tasks"]:
        if task["id"] not in P7_TASKS:
            continue
        prompt = task["prompt"]
        case = {
            "name": task["id"], "status": "FAIL", "seed": 42,
            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
            "oracle_manifest_sha256": p7.MANIFEST_V1_SHA,
        }
        start = time.monotonic()
        try:
            response = request_json(base + "/v1/chat/completions", {
                **CHAT_SETTINGS, "model": model, "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 2048, "seed": 42,
            }, timeout=240)
            choice = response["choices"][0]
            source = p7.extract_code(choice["message"]["content"])
            fixtures = p7.fixtures_for(task, p4_references, reference)
            checked = p7.sandbox_candidate(source, task, fixtures, output / task["id"])
            case.update(
                usage=response.get("usage"), timings=response.get("timings"),
                finish_reason=choice["finish_reason"], fixtures=checked["case_count"],
                fixtures_completed=checked["cases_completed"],
                status="PASS" if checked["passed"] and choice["finish_reason"] == "stop" else "FAIL",
            )
            (output / task["id"] / "response.json").write_text(json.dumps(response, indent=2) + "\n")
        except (OSError, ValueError, AttributeError, KeyError, IndexError, TypeError) as exc:
            case["error"] = str(exc)
        case["elapsed_seconds"] = round(time.monotonic() - start, 3)
        yield case


def loopback_url(value):
    url = urlsplit(value)
    try:
        loopback = url.hostname == "localhost" or ipaddress.ip_address(url.hostname).is_loopback
        port = url.port
    except ValueError:
        loopback, port = False, None
    if (
        url.scheme != "http"
        or not loopback
        or port is None
        or url.username is not None
        or url.password is not None
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise argparse.ArgumentTypeError("Use a direct loopback HTTP address with an explicit port")
    return value.rstrip("/")


def parse_answer(value):
    value = value.strip()
    if value.startswith(("\x60\x60\x60json\n", "\x60\x60\x60\n")) and value.endswith("\n\x60\x60\x60"):
        value = value.split("\n", 1)[1].rsplit("\n", 1)[0]
    try:
        return json.loads(value)
    except ValueError:
        return None


def matches(actual, expected):
    if not isinstance(actual, dict) or actual.keys() != expected.keys():
        return False
    if "expression" not in expected:
        return actual == expected
    expression = actual["expression"]
    try:
        actual_ast = ast.parse(expression.strip(), mode="eval")
        expected_ast = ast.parse(expected["expression"], mode="eval")
    except (AttributeError, SyntaxError, ValueError):
        return False
    return ast.dump(actual_ast) == ast.dump(expected_ast)


def run_case(base, model, name, prompt, expected, timeout, raw_prompt_tokens=None):
    max_tokens = 256 if raw_prompt_tokens is not None else 128
    receipt = {
        "name": name,
        "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
        "expected": expected,
        "max_tokens": max_tokens,
        "status": "FAIL",
    }
    if raw_prompt_tokens is not None:
        receipt["raw_prompt_tokens"] = raw_prompt_tokens
    started = time.monotonic()
    try:
        response = request_json(
            base + "/v1/chat/completions",
            {
                **CHAT_SETTINGS,
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_tokens,
            },
            timeout=timeout,
        )
        receipt["response"] = response
        choice = response["choices"][0]
        actual = parse_answer(choice["message"]["content"])
        receipt["actual"] = actual
        correct = matches(actual, expected) and choice["finish_reason"] == "stop"
        if raw_prompt_tokens is not None:
            usage = response.get("usage", {})
            tokens = usage.get("prompt_tokens")
            reused = (response.get("timings") or {}).get("cache_n")
            if reused is None:
                reused = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
            receipt["cached_prompt_tokens_reported"] = reused
            full_input = (
                isinstance(tokens, int)
                and max(raw_prompt_tokens - 1, int(CONTEXT_TOKENS * 0.95)) <= tokens
                and tokens + max_tokens <= CONTEXT_TOKENS
            )
            receipt["full_input_accounted_for"] = full_input
            correct = correct and full_input and reused == 0
        receipt["status"] = "PASS" if correct else "FAIL"
    except (OSError, ValueError, AttributeError, KeyError, IndexError, TypeError) as exc:
        receipt["error"] = str(exc)
        if hasattr(exc, "read"):
            receipt["error_body"] = exc.read(4096).decode(errors="replace")
    receipt["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return receipt


def near_full_case(base, model, timeout):
    goal = CONTEXT_TOKENS - 1024
    repeats = (CONTEXT_TOKENS - 2048) // 4
    for _ in range(4):
        prompt, expected = content(repeats)
        try:
            tokens = request_json(base + "/tokenize", {"content": prompt, "add_special": True}, timeout=60)
            raw_tokens = len(tokens["tokens"])
        except OSError as exc:
            if getattr(exc, "code", None) not in {404, 405}:
                raise
            counted = request_json(
                base + "/v1/messages/count_tokens",
                {"model": model, "messages": [{"role": "user", "content": prompt}]},
                timeout=60,
            )
            raw_tokens = counted["input_tokens"]
        if goal - 16 <= raw_tokens <= goal:
            return run_case(base, model, "near_full_context", prompt, expected, timeout, raw_tokens)
        if raw_tokens == 0:
            break
        adjustment = round(repeats * (goal - raw_tokens) / raw_tokens)
        repeats = max(1, repeats + (adjustment or (1 if raw_tokens < goal else -1)))
    raise ValueError(f"Unable to size a near-full 128K prompt. Last count was {raw_tokens}")


def screen(base, model, timeout, near_full, near_full_timeout, capabilities=False, capabilities_only=False,
           progress=None, frozen_coding=None):
    receipt = {
        "schema_version": 1,
        "base_url": base,
        "requested_model": model,
        "required_context_tokens": CONTEXT_TOKENS,
        "chat_settings": CHAT_SETTINGS,
        "cases": [],
        "status": "FAIL",
    }
    started = time.monotonic()
    telemetry = Telemetry()
    telemetry.start()

    def save_case(case):
        receipt["cases"].append(case)
        if progress is not None:
            staged = progress.with_suffix(".tmp")
            staged.write_text(json.dumps(receipt, indent=2) + "\n")
            staged.replace(progress)

    try:
        props = request_json(base + "/props", timeout=10)
        receipt["props"] = props
        actual_context = props.get("default_generation_settings", {}).get("n_ctx", props.get("n_ctx"))
        receipt["reported_context_tokens"] = actual_context
        if actual_context != CONTEXT_TOKENS:
            raise ValueError(f"Backend reported n_ctx={actual_context}, expected {CONTEXT_TOKENS}")
        if not capabilities_only:
            for name, prompt, expected in SHORT_CASES:
                save_case(run_case(base, model, name, prompt, expected, timeout))
        if frozen_coding is not None:
            try:
                for case in frozen_coding_cases(base, model, frozen_coding):
                    save_case(case)
            except (OSError, RuntimeError, ValueError) as exc:
                save_case({"name": "p7_oracle_preflight", "status": "BLOCKED", "error": str(exc)})
        if capabilities:
            save_case(tool_round_trip(base, model, timeout))
            if props.get("modalities", {}).get("vision") is False:
                save_case({"name": "native_still_image", "status": "UNSUPPORTED"})
            else:
                save_case({"name": "native_still_image", **vision_smoke(model, base)})
        if near_full:
            save_case(near_full_case(base, model, near_full_timeout))
        receipt["status"] = "PASS" if all(case["status"] == "PASS" for case in receipt["cases"]) else "FAIL"
    except (OSError, ValueError, AttributeError, KeyError, TypeError) as exc:
        receipt["error"] = str(exc)
    finally:
        telemetry.stop()
        receipt["telemetry"] = telemetry.samples
        receipt["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", type=loopback_url, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120, help="Per short case timeout in seconds")
    parser.add_argument("--near-full", action="store_true", help="Also send an actual near-full 128K prompt")
    parser.add_argument("--near-full-timeout", type=int, default=3600)
    parser.add_argument("--capabilities", action="store_true", help="Test grounded tools and native still-image input")
    parser.add_argument("--capabilities-only", action="store_true", help="Reuse prior accuracy results and test only the capabilities")
    args = parser.parse_args()
    if min(args.timeout, args.near_full_timeout) <= 0:
        parser.error("Timeouts must be positive")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as output:
        receipt = screen(
            args.base_url, args.model, args.timeout, args.near_full, args.near_full_timeout,
            capabilities=args.capabilities or args.capabilities_only, capabilities_only=args.capabilities_only,
        )
        json.dump(receipt, output, indent=2)
        output.write("\n")
    print(f"{receipt['status']} {args.model} {args.output}", flush=True)
    raise SystemExit(0 if receipt["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
