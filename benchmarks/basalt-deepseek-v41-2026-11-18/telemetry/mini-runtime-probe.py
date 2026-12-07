"""Read Mini telemetry over the existing SSH connection. Output only allowlisted data."""
import ctypes
import http.client
import json
import os
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit

KEY = Path(r"C:\AI\mini-supervisor\data\secrets.json")
ALLOCATION = {}  # port -> (monotonic time, pid, GPU label); a GPU-label cache only, never identity
STILL_ACTIVE = 259
PROBE_HOST = "127.0.0.1"  # the only address read() connects to; listener identity is resolved for it


def read(port, path, bearer):
    with_connection = http.client.HTTPConnection(PROBE_HOST, port, timeout=0.55)
    try:
        with_connection.request("GET", path, headers={"Authorization": "Bearer " + bearer})
        response = with_connection.getresponse()
        if response.status != 200:
            raise ValueError(response.status)
        return json.loads(response.read(2**20))
    finally:
        with_connection.close()


def parse_listener(netstat_text, host, port):
    """PID that serves host:port (IPv4) according to `netstat -ano -p tcp` text, or "".

    Only IPv4 TCP LISTENING rows on exactly this port count. A listener bound to exactly `host` wins
    (the most specific binding serves the connection). Without one, a 0.0.0.0 wildcard listener is
    accepted only when exactly one PID holds it. Listeners on other addresses (for example a LAN IP)
    never serve `host` and are ignored. Two or more distinct PIDs at the deciding level are ambiguous,
    so the result is "", and the caller then leaves the identity unverified.
    """
    exact, wildcard = set(), set()
    for line in netstat_text.splitlines():
        row = line.split()
        if len(row) != 5 or row[0].upper() != "TCP" or row[3] != "LISTENING" or not row[4].isdecimal():
            continue
        address, sep, bound_port = row[1].rpartition(":")
        if not sep or bound_port != str(port) or row[4] == "0":
            continue
        if address == host:
            exact.add(row[4])
        elif address == "0.0.0.0":
            wildcard.add(row[4])
    chosen = exact or wildcard
    return next(iter(chosen)) if len(chosen) == 1 else ""


def listener_pid(port):
    """PID serving PROBE_HOST:port, read fresh on every call (never cached)."""
    listeners = subprocess.check_output(["netstat", "-ano", "-p", "tcp"], text=True, timeout=0.65)
    return parse_listener(listeners, PROBE_HOST, port)


def process_start(pid):
    """Creation time (FILETIME ticks) of a live process, or None if it cannot be verified."""
    if os.name != "nt" or not str(pid).isdecimal():
        return None
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = kernel32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        created, exited, kernel, user = (ctypes.c_ulonglong() for _ in range(4))
        code = ctypes.c_ulong()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value != STILL_ACTIVE:
            return None
        if not kernel32.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited),
                                        ctypes.byref(kernel), ctypes.byref(user)):
            return None
        return created.value or None
    finally:
        kernel32.CloseHandle(handle)


def gpu_label(pid):
    label = "Allocation unavailable"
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
    return label


def allocation(port):
    """(pid, GPU label). The listener PID is re-read on every call; only the GPU label is cached,
    and only while the same PID holds the port."""
    pid, label = "", "Allocation unavailable"
    try:
        pid = listener_pid(port)
        cached = ALLOCATION.get(port)
        now = time.monotonic()
        if cached and pid and cached[1] == pid and now - cached[0] < 3:
            return pid, cached[2]
        if pid:
            label = gpu_label(pid)
        ALLOCATION[port] = now, pid, label
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        ALLOCATION.pop(port, None)
    return pid, label


def verified_instance(port, pid, start):
    """True only if the same live process (PID + creation time) still holds the port."""
    try:
        return start is not None and process_start(pid) == start and listener_pid(port) == pid
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return False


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
        # Identity is established before the counter read and re-verified after it. Unless the same
        # live process (PID + creation time) holds the port on both sides, id stays None and the
        # monitor computes no rate for this sample.
        pid, row["allocation"] = allocation(url.port)
        try:
            start = process_start(pid) if pid else None
        except (OSError, ValueError, AttributeError):
            start = None
        row["id"] = None
        try:
            slots = read(url.port, "/slots?metrics_only=1", bearer)
            if verified_instance(url.port, pid, start):
                row["id"] = f"{model}/{url.port}/{pid}/{start}"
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
