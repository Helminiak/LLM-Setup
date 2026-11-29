#!/usr/bin/env python3
"""Reduce a TANDEM smoke JSON to compact qualification metrics."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import statistics


def parse_gpu(samples):
    rows = []
    for sample in samples:
        for line in sample.get("gpu_csv", "").splitlines():
            try:
                index, util, memory, power, temp, clock = [float(x.strip()) for x in line.split(",")]
                rows.append((sample["seconds"], int(index), util, memory, power, temp, clock))
            except (ValueError, KeyError):
                continue
    by_gpu = {}
    for index in sorted({row[1] for row in rows}):
        values = [row for row in rows if row[1] == index]
        energy_ws = sum(
            (values[i - 1][4] + values[i][4]) * 0.5 * (values[i][0] - values[i - 1][0])
            for i in range(1, len(values))
        )
        by_gpu[str(index)] = {
            "samples": len(values),
            "utilization_percent_mean": statistics.fmean(row[2] for row in values),
            "utilization_percent_max": max(row[2] for row in values),
            "vram_mib_max": max(row[3] for row in values),
            "power_w_mean": statistics.fmean(row[4] for row in values),
            "power_w_max": max(row[4] for row in values),
            "temperature_c_max": max(row[5] for row in values),
            "sm_clock_mhz_max": max(row[6] for row in values),
            "energy_wh_estimated": energy_ws / 3600.0,
        }
    return by_gpu


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("smoke")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    data = json.loads(Path(args.smoke).read_text())
    samples = data.get("telemetry", [])
    tests = data.get("tests", [])
    completions = [test.get("response", {}) for test in tests if test.get("response")]

    prompt_tokens = completion_tokens = reasoning_tokens = 0
    visible_chars = reasoning_chars = 0
    reasoning_available = True
    ttft = []
    for response in completions:
        usage = response.get("usage") or {}
        visible_chars += len(response.get("content") or "")
        reasoning_chars += len(response.get("reasoning_content") or "")
        prompt_tokens += int(usage.get("prompt_tokens") or 0)
        completion_tokens += int(usage.get("completion_tokens") or 0)
        details = usage.get("completion_tokens_details") or {}
        if "reasoning_tokens" in details:
            reasoning_tokens += int(details["reasoning_tokens"] or 0)
        else:
            reasoning_available = False
        if response.get("time_to_first_token_seconds") is not None:
            ttft.append(response["time_to_first_token_seconds"])

    summary = {
        "schema_version": 1,
        "disposition": "PASS" if tests and all(test.get("status") == "PASS" for test in tests) else "CONDITIONAL PASS",
        "test_statuses": {test.get("name"): test.get("status") for test in tests},
        "elapsed_seconds": data.get("elapsed_seconds"),
        "tokens": {
            "prompt": prompt_tokens,
            "completion_total": completion_tokens,
            "reasoning": reasoning_tokens if reasoning_available else None,
            "visible_estimated": completion_tokens - reasoning_tokens if reasoning_available else None,
            "separation_source": "OpenAI usage.completion_tokens_details" if reasoning_available else "not exposed in all streamed responses",
            "visible_characters": visible_chars,
            "reasoning_characters": reasoning_chars,
        },
        "throughput_completion_tokens_per_second": (
            completion_tokens / sum(response.get("elapsed_seconds", 0) for response in completions)
            if completions else None
        ),
        "ttft_seconds": {
            "median": statistics.median(ttft) if ttft else None,
            "max": max(ttft) if ttft else None,
        },
        "gpu": parse_gpu(samples),
        "expert_omission_counter": data.get("expert_omission_counter"),
        "expert_substitution_counter": data.get("expert_substitution_counter"),
    }
    timing_rows = [response.get("timings") for response in completions if response.get("timings")]
    summary["backend_timings"] = timing_rows
    for output_key, candidates in {
        "prefill_tokens_per_second_mean": ("prompt_per_second", "prompt_tokens_per_second"),
        "generation_tokens_per_second_mean": ("predicted_per_second", "tokens_per_second"),
    }.items():
        values = []
        for row in timing_rows:
            for key in candidates:
                if row.get(key) is not None:
                    values.append(float(row[key]))
                    break
        summary[output_key] = statistics.fmean(values) if values else None

    if len(samples) >= 2:
        first, last = samples[0], samples[-1]
        elapsed = max(last["seconds"] - first["seconds"], 1e-9)
        m0, m1 = first.get("memory", {}), last.get("memory", {})
        mem_total = max((sample.get("memory", {}).get("MemTotal", 0) for sample in samples), default=0)
        min_available = min((sample.get("memory", {}).get("MemAvailable", mem_total) for sample in samples), default=0)
        summary["memory"] = {
            "ram_total_bytes": mem_total,
            "ram_used_max_bytes": mem_total - min_available if mem_total else None,
            "swap_used_max_bytes": max(
                (sample.get("memory", {}).get("SwapTotal", 0) - sample.get("memory", {}).get("SwapFree", 0) for sample in samples),
                default=0,
            ),
        }
        if "nvme0_read_sectors" in first and "nvme0_read_sectors" in last:
            read_bytes = max(0, last["nvme0_read_sectors"] - first["nvme0_read_sectors"]) * 512
            summary["nvme"] = {
                "read_bytes": read_bytes,
                "read_mib_per_second_average": read_bytes / elapsed / 1048576,
                "scope": "host root NVMe aggregate during smoke",
            }
        cpu_samples = [sample for sample in samples if sample.get("cpu_jiffies")]
        if len(cpu_samples) >= 2:
            a, b = cpu_samples[0]["cpu_jiffies"], cpu_samples[-1]["cpu_jiffies"]
            delta = [end - begin for begin, end in zip(a, b)]
            total = sum(delta)
            idle = sum(delta[i] for i in (3, 4) if i < len(delta))
            summary["cpu_utilization_percent_average"] = 100.0 * (total - idle) / total if total else None
        energy = [sample for sample in samples if sample.get("cpu_package_energy_uj") is not None]
        if len(energy) >= 2:
            delta_uj = energy[-1]["cpu_package_energy_uj"] - energy[0]["cpu_package_energy_uj"]
            summary["cpu_package_energy_wh"] = delta_uj / 3.6e9 if delta_uj >= 0 else None
            summary["cpu_package_power_w_average"] = delta_uj / 1e6 / elapsed if delta_uj >= 0 else None
        temperatures = [
            value
            for sample in samples
            for value in sample.get("host_temperatures_c", {}).values()
            if -20 < value < 150
        ]
        summary["host_temperature_c_max"] = max(temperatures) if temperatures else None

    gpu_energy = sum(row.get("energy_wh_estimated", 0) for row in summary["gpu"].values())
    summary["energy_efficiency"] = {
        "gpu_energy_wh_estimated": gpu_energy,
        "completion_tokens_per_gpu_wh": completion_tokens / gpu_energy if gpu_energy > 0 else None,
        "scope": "entire smoke window including lifecycle; GPU-only unless CPU package energy is present",
    }
    if summary.get("cpu_package_energy_wh") is not None:
        system_partial = gpu_energy + summary["cpu_package_energy_wh"]
        summary["energy_efficiency"].update({
            "gpu_plus_cpu_package_energy_wh": system_partial,
            "completion_tokens_per_gpu_plus_cpu_package_wh": completion_tokens / system_partial if system_partial > 0 else None,
            "excludes": "motherboard, DRAM, NVMe and conversion losses",
        })

    log = "\n".join(data.get("backend_log_excerpt", []))
    rates = re.findall(r"expert cache\s+([0-9.]+)% hit", log, flags=re.IGNORECASE)
    summary["expert_cache_hit_percent_observed"] = [float(value) for value in rates]
    Path(args.output).write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
