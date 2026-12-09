"""Read Mini telemetry over the existing SSH connection. Output only allowlisted data."""
import http.client
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit
import psutil

KEY = Path(r"C:\AI\mini-supervisor\data\secrets.json")
ALLOCATION = {}
GPU_CACHE = [0.0, []]
HOST_CACHE = [0.0, {}]

def host_snapshot():
    now = time.monotonic()
    if now-HOST_CACHE[0] < 3:
        return HOST_CACHE[1]
    try:
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        disk = psutil.disk_usage("C:\\")
        HOST_CACHE[:] = [now, {"cpu_util": psutil.cpu_percent(interval=None),
                             "memory_total_mib": round(mem.total/1048576, 1),
                             "memory_available_mib": round(mem.available/1048576, 1),
                             "swap_used_mib": round(swap.used/1048576, 1),
                             "storage_used_pct": round(disk.percent, 1),
                             "uptime_s": int(time.time()-psutil.boot_time())}]
    except (OSError, ValueError):
        pass
    return HOST_CACHE[1]

def gpu_snapshot():
    now = time.monotonic()
    if now-GPU_CACHE[0] < 3:
        return GPU_CACHE[1]
    try:
        raw = subprocess.check_output(["nvidia-smi",
            "--query-gpu=index,uuid,name,memory.used,memory.free,memory.total,utilization.gpu,utilization.memory,power.draw,power.limit,temperature.gpu,clocks.current.graphics,clocks.current.memory,pcie.link.gen.current,pcie.link.width.current",
            "--format=csv,noheader,nounits"], text=True, timeout=0.8)
        devices = []
        for line in raw.splitlines():
            p = [x.strip() for x in line.split(",")]
            if len(p) != 15:
                continue
            number = lambda value: float(value) if re.fullmatch(r"\d+(?:\.\d+)?", value) else None
            devices.append({"index": int(p[0]), "uuid": p[1], "name": p[2],
                            "used_mib": number(p[3]), "free_mib": number(p[4]),
                            "total_mib": number(p[5]), "util": number(p[6]),
                            "memory_util": number(p[7]), "power_w": number(p[8]),
                            "power_limit_w": number(p[9]), "temp_c": number(p[10]),
                            "core_clock_mhz": number(p[11]), "memory_clock_mhz": number(p[12]),
                            "pcie_gen": number(p[13]), "pcie_width": number(p[14])})
        GPU_CACHE[:] = [now, devices]
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return GPU_CACHE[1]


def read(port, path, bearer):
    with_connection = http.client.HTTPConnection("127.0.0.1", port, timeout=0.55)
    try:
        with_connection.request("GET", path, headers={"Authorization": "Bearer " + bearer})
        response = with_connection.getresponse()
        if response.status != 200:
            raise ValueError(response.status)
        return json.loads(response.read(2**20))
    finally:
        with_connection.close()


def allocation(port):
    now = time.monotonic()
    cached = ALLOCATION.get(port)
    if cached and now - cached[0] < 3:
        return cached[1:5]
    pid, label, model_file, fingerprint = "", "Allocation unavailable", None, None
    try:
        listeners = subprocess.check_output(["netstat", "-ano", "-p", "tcp"], text=True, timeout=0.65)
        for line in listeners.splitlines():
            row = line.split()
            if len(row) == 5 and row[1].endswith(f":{port}") and row[3] == "LISTENING":
                pid = row[4]
                break
        if cached and pid == cached[1] and now - cached[5] < 60:
            ALLOCATION[port] = (now, *cached[1:])
            return cached[1:5]
        apps = subprocess.check_output(
            ["nvidia-smi", "--query-compute-apps=pid,gpu_uuid", "--format=csv,noheader"],
            text=True, timeout=0.65)
        uuids = set()
        for line in apps.splitlines():
            fields = [field.strip() for field in line.split(",")]
            if len(fields) == 2 and fields[0] == pid:
                uuids.add(fields[1])
        devices = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=index,uuid", "--format=csv,noheader"],
            text=True, timeout=0.65)
        gpus = []
        for line in devices.splitlines():
            index, uuid = [field.strip() for field in line.split(",", 1)]
            if uuid in uuids and index.isdecimal():
                gpus.append(f"GPU {index}")
        if gpus:
            label = " + ".join(sorted(gpus))
        if pid:
            command = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command",
                 f"(Get-CimInstance Win32_Process -Filter 'ProcessId={pid}').CommandLine"],
                text=True, timeout=3).strip()
            match = re.search(r"(?:--model|-m)\s+(?:\"([^\"]+)\"|(\S+))", command)
            if match:
                model_file = match.group(1) or match.group(2)
                fingerprint = hashlib.sha256(command.encode("utf-8")).hexdigest()[:16]
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    ALLOCATION[port] = now, pid, label, model_file, fingerprint, now
    return pid, label, model_file, fingerprint


def sample():
    bearer = json.loads(KEY.read_text(encoding="utf-8-sig"))["model_key"]
    rows = []
    live_ports = set()
    for raw in read(8080, "/running", bearer)["running"]:
        model = raw["model"]
        row = {"model": model, "id": model, "allocation": "Allocation unavailable",
               "managed": True, "state": {"starting": "loading", "stopping": "unloading"}.get(
                   raw["state"], "unavailable")}
        rows.append(row)
        if raw["state"] != "ready":
            continue
        url = urlsplit(raw.get("proxy", ""))
        if (url.scheme != "http" or not url.port or
                url.netloc not in (f"127.0.0.1:{url.port}", f"localhost:{url.port}") or
                url.path not in ("", "/") or url.query or url.fragment or url.port == 8080):
            continue
        live_ports.add(url.port)
        pid, row["allocation"], model_file, fingerprint = allocation(url.port)
        row["alias"] = model
        if model_file:
            row["model"] = Path(model_file).name
            row["model_file"] = model_file
        if fingerprint:
            row["fingerprint"] = fingerprint
        row["port"] = url.port
        row["id"] = f"{model}/{url.port}/{pid}/{fingerprint or 'unknown'}"
        if pid:
            try:
                row["memory_mib"] = round(psutil.Process(int(pid)).memory_info().rss/1048576, 1)
            except (OSError, ValueError, psutil.Error):
                pass
        try:
            slots = read(url.port, "/slots?metrics_only=1", bearer)
            if not isinstance(slots, list):
                continue
            row["slots"] = []
            for slot in slots:
                reduced = {key: slot.get(key) for key in ("id", "id_task", "is_processing")}
                duration = slot.get("decode_duration_s")
                if isinstance(duration, (int, float)) and not isinstance(duration, bool) and duration > 0:
                    reduced["decode_duration_s"] = duration
                tokens = slot.get("next_token")
                if isinstance(tokens, list) and tokens and isinstance(tokens[0], dict):
                    reduced["next_token"] = [{"n_decoded": tokens[0].get("n_decoded")}]
                row["slots"].append(reduced)
            row["state"] = None
        except (OSError, ValueError, http.client.HTTPException):
            continue
    for port in ALLOCATION.keys() - live_ports:
        del ALLOCATION[port]
    return "online", rows, gpu_snapshot(), host_snapshot()


if __name__ == "__main__":
    try:
        while True:
            begin = time.monotonic()
            try:
                snapshot = sample()
            except ConnectionRefusedError:
                snapshot = ("offline", [], [])
                ALLOCATION.clear()
            except Exception:
                snapshot = ("unavailable", [], [])
                ALLOCATION.clear()
            print(json.dumps([time.monotonic() - begin, time.time(), snapshot]), flush=True)
            time.sleep(max(0.05, 0.4 - (time.monotonic() - begin)))
    except (BrokenPipeError, KeyboardInterrupt):
        pass
