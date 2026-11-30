"""Read Mini telemetry over the existing SSH connection. Output only allowlisted data."""
import http.client
import json
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit

KEY = Path(r"C:\AI\mini-supervisor\data\secrets.json")
ALLOCATION = {}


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
        return cached[1:]
    pid, label = "", "Allocation unavailable"
    try:
        listeners = subprocess.check_output(["netstat", "-ano", "-p", "tcp"], text=True, timeout=0.65)
        for line in listeners.splitlines():
            row = line.split()
            if len(row) == 5 and row[1].endswith(f":{port}") and row[3] == "LISTENING":
                pid = row[4]
                break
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
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    ALLOCATION[port] = now, pid, label
    return pid, label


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
        pid, row["allocation"] = allocation(url.port)
        row["id"] = f"{model}/{url.port}/{pid}"
        try:
            slots = read(url.port, "/slots?metrics_only=1", bearer)
            if not isinstance(slots, list):
                continue
            row["slots"] = []
            for slot in slots:
                reduced = {key: slot.get(key) for key in ("id", "id_task", "is_processing")}
                tokens = slot.get("next_token")
                if isinstance(tokens, list) and tokens and isinstance(tokens[0], dict):
                    reduced["next_token"] = [{"n_decoded": tokens[0].get("n_decoded")}]
                row["slots"].append(reduced)
            row["state"] = None
        except (OSError, ValueError, http.client.HTTPException):
            continue
    for port in ALLOCATION.keys() - live_ports:
        del ALLOCATION[port]
    return "online", rows, []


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
