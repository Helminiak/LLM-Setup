"""Read-only Apple host resources; no GPU memory is presented as dedicated VRAM."""
import json
import http.client
import re
import subprocess
import time


def ollama_state():
    """Observe the installed local service without admitting it as a worker."""
    connection = http.client.HTTPConnection("127.0.0.1", 11434, timeout=0.7)
    try:
        connection.request("GET", "/api/ps")
        response = connection.getresponse()
        if response.status != 200:
            return {"ollama_online": None, "ollama_loaded_models": None}
        raw = response.read(16385)
        if len(raw) > 16384:
            return {"ollama_online": None, "ollama_loaded_models": None}
        data = json.loads(raw)
        if not isinstance(data, dict) or not isinstance(data.get("models"), list):
            return {"ollama_online": None, "ollama_loaded_models": None}
        names = ["".join(ch if ch.isprintable() else "?" for ch in item["name"])
                 .encode("utf-8", "replace")[:128].decode("utf-8", "ignore")
                 for item in data["models"][:8]
                 if isinstance(item, dict) and isinstance(item.get("name"), str)]
        return {"ollama_online": True, "ollama_loaded_models": names}
    except (OSError, ValueError, http.client.HTTPException, RecursionError):
        return {"ollama_online": None, "ollama_loaded_models": None}
    finally:
        connection.close()


def command(args, timeout=2):
    try:
        return subprocess.check_output(args, text=True, timeout=timeout, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return ""


def sample():
    mem_raw = command(["sysctl", "-n", "hw.memsize"]).strip()
    total = int(mem_raw) if mem_raw.isdecimal() else None
    vm = command(["vm_stat"])
    page_match = re.search(r"page size of (\d+) bytes", vm)
    page = int(page_match.group(1)) if page_match else 16384
    pages = {key: int(value.replace(".", "")) for key, value in
             re.findall(r"^Pages ([^:]+):\s*(\d+\.?)[\r\n]", vm, re.M)}
    available = page * sum(pages.get(key, 0) for key in
                           ("free", "inactive", "speculative", "purgeable"))
    swap_raw = command(["sysctl", "-n", "vm.swapusage"])
    swap_match = re.search(r"used\s*=\s*([\d.]+)([MG])", swap_raw)
    swap_mib = float(swap_match.group(1)) * (1024 if swap_match.group(2) == "G" else 1) if swap_match else None
    disk = command(["df", "-Pk", "/"]).splitlines()
    storage_pct = None
    if len(disk) > 1:
        match = re.search(r"(\d+)%", disk[1])
        storage_pct = float(match.group(1)) if match else None
    boot = command(["sysctl", "-n", "kern.boottime"])
    boot_match = re.search(r"sec\s*=\s*(\d+)", boot)
    process_rows = command(["ps", "-axo", "rss=,comm="]).splitlines()
    sessions = []
    for line in command(["ps", "-axo", "pid=,lstart=,comm="]).splitlines():
        parts = line.split(None, 6)
        if len(parts) == 7 and "llama-server" in parts[6].lower():
            sessions.append("/".join(parts[:6]))
    inference_kib = 0
    for line in process_rows:
        parts = line.split(None, 1)
        if len(parts) == 2 and parts[0].isdigit() and any(
            name in parts[1].lower() for name in ("llama-server", "ollama runner", "mlx_lm.server")):
            inference_kib += int(parts[0])
    return {"unified_memory_total_mib": round(total/1048576, 1) if total else None,
            "memory_available_mib": round(available/1048576, 1) if total else None,
            "swap_used_mib": round(swap_mib, 1) if swap_mib is not None else None,
            "storage_used_pct": storage_pct,
            "inference_process_mib": round(inference_kib/1024, 1),
            "inference_session": ",".join(sorted(sessions)) or None,
            "uptime_s": int(time.time()-int(boot_match.group(1))) if boot_match else None,
            "gpu_util": None, "thermal_state": None, "telemetry_at": time.time(),
            **ollama_state()}


if __name__ == "__main__":
    try:
        while True:
            print(json.dumps(sample(), ensure_ascii=False), flush=True)
            time.sleep(5)
    except (BrokenPipeError, KeyboardInterrupt):
        pass
