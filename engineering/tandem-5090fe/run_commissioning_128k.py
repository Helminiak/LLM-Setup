#!/usr/bin/env python3
"""Run one protected, isolated llama-swap qualification at 131072 tokens."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import signal
import socket
import subprocess
import time

import yaml

from commissioning_profiles import launch_profile, model_alias
from qualify_128k import screen
from smoke_test import request_json


FRONT = 18281
BACK = 18282
PRODUCTION = Path.home() / ".config/llama-swap/config.yaml"
LEASE_GUARD = Path.home() / ".local/state/inference-research/p7-19-2026-11-11/dashboard/bin/lease_guard.sh"
ROLES = ("basalt-iq4-xs", "basalt-q4-k-xl", "signal", "gsq-coder", "gyro-l-abl", "deepseek", "strata")


def prepare_profile(role):
    if role == "signal":
        alias = "commissioning-signal-128k"
        model = Path("/mnt/llm/model-candidates/commissioning-signal")
        weights = model / "Signal-3.8-Flash-Next-AP-IQ4_XS.gguf"
        projector = model / "mmproj-F16.gguf"
        if weights.stat().st_size != 90447294816 or projector.stat().st_size != 904004128:
            raise RuntimeError("Signal download has not passed artifact admission")
        engine = Path.home() / "engines/tandem.cpp/v0.5.2-8d077f9fac33-sm120/llama-server"
        argv = [
            str(LEASE_GUARD), str(engine), "-m", str(weights), "--mmproj", str(projector),
            "--alias", alias, "--host", "127.0.0.1", "--port", str(BACK),
            "--ctx-size", "131072", "--cache-type-k", "f16", "--cache-type-v", "f16",
            "--n-gpu-layers", "99", "--device", "CUDA0,CUDA1", "--split-mode", "layer",
            "--tensor-split", "1,1", "-cmoe", "--moe-cache-mib", "16384", "--cache-ram", "0",
            "--parallel", "1", "--batch-size", "512", "--ubatch-size", "256", "--flash-attn", "on",
            "--spec-type", "none", "--fit", "off", "--no-context-shift", "--jinja", "--no-webui",
        ]
        return alias, argv, {
            "CUDA_VISIBLE_DEVICES": "0,1", "CUDA_DEVICE_ORDER": "PCI_BUS_ID",
            "LLAMA_MOE_TAIL_SKIP": "0", "LD_LIBRARY_PATH": str(engine.parent),
        }
    if role == "strata":
        previous = Path.home() / ".local/state/strata-5090fe/128k-20261130/swap.yaml"
        alias, recipe = next(iter(yaml.safe_load(previous.read_text())["models"].items()))
        argv = shlex.split(recipe["cmd"].replace("${PORT}", str(BACK)))
        return alias, argv, dict(entry.split("=", 1) for entry in recipe["env"])
    return model_alias(role), *launch_profile(role, BACK)


def ready(front, process):
    end = time.monotonic() + 15
    while time.monotonic() < end:
        if process.poll() is not None:
            raise RuntimeError(f"Isolated llama-swap exited {process.returncode}")
        try:
            return request_json(front + "/v1/models", timeout=2)
        except OSError:
            time.sleep(0.5)
    raise TimeoutError("Isolated llama-swap did not expose its model list")


def stop_owned(process):
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=90)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=15)


def verify_idle():
    if request_json("http://127.0.0.1:8080/running", timeout=5)["running"]:
        raise RuntimeError("Production llama-swap is serving a model")
    for port in (FRONT, BACK):
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                raise RuntimeError(f"Commissioning port {port} is in use")


def run(role, output):
    record = {"role": role, "context_tokens": 131072, "status": "FAIL"}
    production = hashlib.sha256(PRODUCTION.read_bytes()).hexdigest()
    try:
        verify_idle()
        alias, argv, env = prepare_profile(role)
        record.update(alias=alias, argv=argv, environment=env)
        config = {
            "healthCheckTimeout": 420,
            "startPort": BACK,
            "models": {
                alias: {
                    "cmd": shlex.join(argv),
                    "env": [f"{key}={value}" for key, value in env.items()],
                    "proxy": f"http://127.0.0.1:{BACK}",
                    "checkEndpoint": "/health", "ttl": 0, "unloadTimeout": 75,
                },
            },
        }
        cfg = output / "llama-swap.yaml"
        cfg.write_text(yaml.safe_dump(config, sort_keys=False))
        front = f"http://127.0.0.1:{FRONT}"
        direct = f"http://127.0.0.1:{BACK}"
        swap = str(Path.home() / ".local/bin/llama-swap")
        subprocess.run([swap, "-config", str(cfg), "-validate"], check=True)
        with (output / "server.log").open("w") as log:
            process = subprocess.Popen(
                [swap, "-config", str(cfg), "-listen", f"127.0.0.1:{FRONT}"],
                stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
            )
            try:
                assert [item["id"] for item in ready(front, process)["data"]] == [alias]
                start = time.monotonic()
                props = request_json(front + f"/upstream/{alias}/props", timeout=440)
                record["startup_s"] = round(time.monotonic() - start, 3)
                record["startup_ctx"] = props["default_generation_settings"]["n_ctx"]
                if record["startup_ctx"] != 131072:
                    raise RuntimeError(f"Engine reports {record['startup_ctx']} context")
                (output / "hermes-profile.yaml").write_text(yaml.safe_dump({
                    "model": {
                        "api_mode": "chat_completions", "base_url": front + "/v1",
                        "default": alias, "context_length": 131072, "provider": "custom",
                        "supports_vision": bool(props.get("modalities", {}).get("vision")),
                    },
                    "compression": {"enabled": True, "threshold": 0.8},
                    "platform_toolsets": {"cli": []},
                }, sort_keys=False))
                record["screen"] = screen(
                    direct, alias, 180, role.startswith("basalt") or role == "signal", 3600,
                    capabilities=role.startswith("basalt") or role in {"signal", "strata"},
                    capabilities_only=role == "strata",
                    progress=output / "progress.json",
                    frozen_coding=None if role == "strata" else output / "p7",
                )
                record["status"] = record["screen"]["status"]
            finally:
                stop_owned(process)
        record["owned_server_stopped"] = process.poll() is not None
    except (OSError, ValueError, KeyError, RuntimeError, AssertionError, subprocess.SubprocessError) as exc:
        record["error"] = str(exc)
        if hasattr(exc, "read"):
            record["error_body"] = exc.read(4096).decode(errors="replace")
    record["production_configuration_unchanged"] = hashlib.sha256(PRODUCTION.read_bytes()).hexdigest() == production
    if not record["production_configuration_unchanged"]:
        record["status"] = "FAIL"
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=ROLES)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    output = args.directory.resolve()
    output.mkdir(parents=True, exist_ok=False)
    record = run(args.role, output)
    (output / "result.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps({key: record.get(key) for key in ("role", "status", "error", "startup_ctx")}), flush=True)
    return record["status"] != "PASS"


if __name__ == "__main__":
    raise SystemExit(main())
