#!/usr/bin/env python3
"""llama-swap 'Reality' tab: front door on :18080 that proxies llama-swap (:8080) unchanged,
injects one extra sidebar tab, and serves /_reality/ (what is really running on GPUs/ports).
Read-only: never starts/stops anything."""
import json, os, re, subprocess, sys, time, http.client, hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import base64, math, select, socket, threading
from pathlib import Path
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fleet_store import FleetStore
from fleet_requests import RequestTracker

LISTEN = ("127.0.0.1", 18080)
UPSTREAM = ("127.0.0.1", 8080)
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers",
       "transfer-encoding", "upgrade", "content-length", "content-encoding"}

def run(cmd, t=6):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=t).stdout
    except Exception:
        return ""

def proc_info(pid):
    try:
        args = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0")
        args = [a.decode(errors="replace") for a in args if a]
        cg = open(f"/proc/{pid}/cgroup").read().strip().split("/")[-1]
        ppid = int(re.search(r"PPid:\s+(\d+)", open(f"/proc/{pid}/status").read()).group(1))
        started = os.stat(f"/proc/{pid}").st_mtime
    except Exception:
        return None
    def opt(*names):
        for i, a in enumerate(args):
            if a in names and i + 1 < len(args):
                return args[i + 1]
        return None
    model_file = opt("-m", "--model")
    port = int(opt("--port") or 0) or None
    # Basalt's HTTP wrapper owns the listener; its GPU child owns the allocation.
    config_path = opt("--config") if "serve.server" in args else None
    if config_path:
        try:
            config_data = json.loads(Path(config_path).read_text(encoding="utf-8"))
            port = int(config_data.get("server", {}).get("port") or 0) or port
            models = config_data.get("models", [])
            if len(models) == 1 and isinstance(models[0], dict):
                model_file = models[0].get("model") or model_file
        except (OSError, ValueError, TypeError):
            pass
    adapters = []
    for flag in ("--lora", "--lora-scaled"):
        adapters.extend(os.path.basename(args[j + 1]) for j, arg in enumerate(args[:-1]) if arg == flag)
    config = {"model": model_file, "adapters": adapters,
              "context": opt("-c", "--ctx-size"), "engine": os.path.basename(args[0])}
    fingerprint = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[:16]
    return {"pid": pid, "ppid": ppid, "unit": cg if cg.endswith(".service") else None,
            "model_file": model_file, "alias": opt("--alias", "-a"),
            "adapters": adapters, "context": config["context"], "fingerprint": fingerprint,
            "port": port, "cpu_only": opt("--device") == "none" or opt("-ngl", "--n-gpu-layers") == "0",
            "since": started}


def _comm(pid):
    try:
        return open(f"/proc/{pid}/comm").read().strip()
    except Exception:
        return None

def _cmdline(pid):
    try:
        return [a.decode(errors="replace") for a in open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0") if a]
    except Exception:
        return []

def is_basalt_server(pid):
    # BASALT serve process: python3 running serve.server with the engine binary (bin/basalt).
    args = _cmdline(pid)
    return (("serve.server" in args and any(a.endswith("/bin/basalt") for a in args))
            or (_comm(pid) == "basalt" and "--serve" in args))

def is_model_server(pid):
    return _comm(pid) == "llama-server" or is_basalt_server(pid)

def ancestors(pid, depth=12):
    out, cur = [], pid
    for _ in range(depth):
        try:
            cur = int(re.search(r"PPid:\s+(\d+)", open(f"/proc/{cur}/status").read()).group(1))
        except Exception:
            break
        if cur <= 1:
            break
        out.append(cur)
    return out

def attribute_gpu(server_infos, gpu_by_pid):
    # Each GPU compute process counts once, under the model server that is it or one of its ancestors.
    out = {}
    for gp, per_gpu in gpu_by_pid.items():
        chain = [gp] + ancestors(gp)
        owner = next((a for a in chain if a in server_infos and server_infos[a].get("port")), None)
        if owner is None:
            owner = next((a for a in chain if a in server_infos), None)
        if owner is None:
            continue
        slot = out.setdefault(owner, {})
        for idx, mib in per_gpu.items():
            slot[idx] = slot.get(idx, 0) + mib
    return out

def status():
    gpus = []
    uuid2idx = {}
    for line in run(["nvidia-smi", "--query-gpu=index,uuid,name,memory.used,memory.total,utilization.gpu,power.draw,power.limit,temperature.gpu",
                     "--format=csv,noheader,nounits"]).strip().splitlines():
        p = [x.strip() for x in line.split(",")]
        if len(p) >= 9:
            uuid2idx[p[1]] = int(p[0])
            fl = lambda v: round(float(v), 1) if re.match(r"^[0-9.]+$", v) else None
            gpus.append({"index": int(p[0]), "uuid": p[1], "name": p[2], "used_mib": int(p[3]), "total_mib": int(p[4]), "util": int(p[5]),
                         "power_w": fl(p[6]), "power_limit_w": fl(p[7]), "temp_c": fl(p[8])})
    gpu_mem = {}
    for line in run(["nvidia-smi", "--query-compute-apps=pid,gpu_uuid,used_memory", "--format=csv,noheader,nounits"]).strip().splitlines():
        p = [x.strip() for x in line.split(",")]
        if len(p) >= 3 and p[0].isdigit() and p[2].isdigit():
            gpu_mem.setdefault(int(p[0]), {})[uuid2idx.get(p[1], -1)] = int(p[2])
    swap_pid = None
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            if open(f"/proc/{pid}/comm").read().strip() == "llama-swap":
                swap_pid = int(pid); break
        except Exception:
            pass
    servers = []
    infos = {}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        if not is_model_server(int(pid)):
            continue
        i = proc_info(int(pid))
        if i:
            infos[i["pid"]] = i
    attributed = attribute_gpu(infos, gpu_mem)
    for pid, i in infos.items():
        basalt = is_basalt_server(pid)
        managed = swap_pid in ancestors(pid) if swap_pid else False
        i["backend"] = "basalt" if basalt else "llama.cpp"
        # The endpoint alias is a route, not the identity of the resident model.
        if i["model_file"]:
            i["model_identity"] = os.path.basename(i["model_file"])
        i["owner"] = "llama-swap" if managed else (i["unit"] or "unknown (not llama-swap)")
        i["managed_by_llama_swap"] = managed
        i["gpu_mib"] = attributed.get(pid, {})
        i["uptime_s"] = int(time.time() - i["since"])
        servers.append(i)
    try:
        running = get_running("http://127.0.0.1:8080")
    except (OSError, ValueError, http.client.HTTPException):
        running = None
    gpu_users = sum(1 for s in servers if s["gpu_mib"])
    return {"time": time.time(), "gpus": gpus, "servers": servers, "llama_swap_running": running,
            "summary": f"{gpu_users} model server(s) on GPU; llama-swap reports {0 if running is None else len(running)} running"}

# No polling goes through llama-swap's model-selecting proxy.
SLOTS = "/slots?metrics_only=1"
STALE = 2.5
INTERVAL = 0.4
LOCK = threading.Lock()
SNAPSHOTS = {}
HOSTS = {
    "5090fe": ("5090FE", "RTX 5090 GPU 0 / GPU 1"),
    "mini-pc": ("MINI-PC", "GTX 1080 Ti"),
    "mac-air": ("MacBook Air", "Apple GPU / Metal"),
}
# Explicitly retired by the operator. Retained in the production catalog for rollback.
RETIRED = (
    "basalt-deepseek-v41",
    "basalt-qwen38-flash-iq4-vision",
    "basalt-qwen38-flash-q4kxl-vision",
)
TRANSITIONS = {"starting": "loading", "stopping": "unloading"}
HISTORY_TTL = 86400.0
MAX_POINTS_PER_SERIES = 216000
TREND = {}
TREND_LOCK = threading.Lock()
POWER_MAX = {}
POWER_LOCK = threading.Lock()
STORE = None
REQUESTS = None
STORAGE_ERROR = None
REGISTRY = os.path.expanduser("~/.hermes/registry/machines.json")


def rate_label(rate, state):
    if rate is not None:
        return "%.1f tok/s" % rate
    if state == "idle":
        return "idle"
    return "unknown"


def record_trend(host, health, models, gpus, now):
    if health != "online":
        return
    with TREND_LOCK:
        series = TREND.setdefault(host, {})
        seen = set()
        for m in models:
            if not isinstance(m, dict):
                continue
            mid = m.get("id") or m.get("model")
            if not mid:
                continue
            seen.add(mid)
            rate = m.get("rate") if isinstance(m.get("rate"), (int, float)) else None
            s = series.setdefault(mid, {"name": m.get("model") or mid, "points": []})
            s["points"].append([now, round(rate, 1) if rate is not None else None])
            s["points"] = [p for p in s["points"] if now - p[0] <= HISTORY_TTL][-MAX_POINTS_PER_SERIES:]
        # Keep old model/configuration series after a lane goes idle or unloads.
        for mid in list(series):
            if mid not in seen:
                series[mid]["points"] = [p for p in series[mid]["points"] if now - p[0] <= HISTORY_TTL]
                if not series[mid]["points"]:
                    del series[mid]
    with POWER_LOCK:
        for g in gpus:
            if isinstance(g, dict) and isinstance(g.get("power_w"), (int, float)):
                key = f"{host}:{g.get('index')}"
                cur = POWER_MAX.get(key)
                if cur is None or g["power_w"] > cur:
                    POWER_MAX[key] = g["power_w"]


def trend_snapshot(host, now, fresh):
    with TREND_LOCK:
        t = TREND.get(host)
        if not t:
            return {"models": {}, "stale": not fresh}
        return {"models": {mid: {"name": s.get("name") or mid,
                                  "points": [p for p in s["points"] if now - p[0] <= HISTORY_TTL]}
                             for mid, s in t.items()},
                "stale": not fresh}



def registry_machine(host):
    with open(REGISTRY) as stream:
        return json.load(stream)["machines"][host]


def request_json(base, path, headers=None, timeout=0.65):
    """Fixed read-only paths, with no redirects or proxy environment."""
    if path not in ("/running", "/health", SLOTS, "/v1/models"):
        raise ValueError(path)
    url = urlparse(base)
    connection = (http.client.HTTPSConnection if url.scheme == "https"
                  else http.client.HTTPConnection)(url.hostname, url.port, timeout=timeout)
    try:
        connection.request("GET", path, headers=headers or {})
        response = connection.getresponse()
        body = response.read(2**20)
        try:
            return response.status, json.loads(body)
        except (ValueError, UnicodeError):
            return response.status, None
    finally:
        connection.close()


def loopback_backend(proxy):
    url = urlparse(proxy)
    if (url.scheme == "http" and url.port != UPSTREAM[1] and url.netloc in (f"localhost:{url.port}", f"127.0.0.1:{url.port}")
            and url.port and url.path in ("", "/") and not url.query and not url.fragment):
        return f"http://127.0.0.1:{url.port}"
    raise ValueError("backend is not a direct loopback origin")


def slot_state(slot):
    """Normalize only fields that can establish runtime phase and counter continuity."""
    if "state" in slot:
        phase = {"idle": "idle", "prefill": "prefill", "decoding": "generating"}.get(slot["state"])
        task, count = slot.get("request_id", slot.get("id_task")), slot.get("generated")
    elif slot.get("is_processing") is False:
        phase, task, count = "idle", None, None
    elif slot.get("is_processing") is True:
        tokens = slot.get("next_token")
        count = tokens[0].get("n_decoded") if tokens and isinstance(tokens[0], dict) else None
        phase = ("generating" if count > 0 else "prefill") if type(count) is int and count >= 0 else None
        task = slot.get("id_task")
    else:
        phase, task, count = None, None, None
    return slot.get("id"), phase, task, count


def phases(slots, previous, now):
    if not isinstance(slots, list) or not slots:
        return "unavailable", None, {}
    states, recent, rate = set(), {}, 0.0
    for slot in slots:
        if not isinstance(slot, dict):
            return "unavailable", None, {}
        sid, phase, task, count = slot_state(slot)
        states.add(phase or "unavailable")
        if phase != "generating" or sid is None or task is None or type(count) is not int:
            continue
        recent[sid] = (task, count, now)
        old = previous.get(sid)
        if old and old[0] == task and count > old[1] and 0 < now - old[2] <= STALE:
            rate += (count - old[1]) / (now - old[2])
    state = next(s for s in ("generating", "prefill", "unavailable", "idle") if s in states)
    return state, round(rate, 1) if rate else None, recent


def measured_output_delta(slots, previous, now):
    """Count only same-task positive decode-counter changes used by the TPS estimator."""
    if not isinstance(slots, list):
        return None
    total = 0
    known = False
    for slot in slots:
        if not isinstance(slot, dict):
            continue
        sid, phase, task, count = slot_state(slot)
        if phase != "generating" or sid is None or task is None or type(count) is not int:
            continue
        old = previous.get(sid)
        if old and old[0] == task and count >= old[1] and 0 < now-old[2] <= STALE:
            total += count-old[1]
            known = True
    return total if known else None


def physical_device(host, row):
    allocation_name = row.get("allocation") or ""
    if host == "mac-air":
        return "Metal"
    if host == "mini-pc":
        return "GTX 1080 Ti"
    if "GPU 0" in allocation_name:
        return "RTX 5090 GPU 0"
    if "GPU 1" in allocation_name:
        return "RTX 5090 GPU 1"
    return "CPU" if allocation_name == "CPU" else "unattributed"


def backend_sample(base, headers=None):
    try:
        code, slots = request_json(base, SLOTS, headers)
        if code == 200 and isinstance(slots, list) and all(isinstance(row, dict) for row in slots):
            # Keep prompts, generations and request parameters out of telemetry.
            return [normalize_slot(row) for row in slots], None
        code, health = request_json(base, "/health", headers)
        if code == 503 and isinstance(health, dict):
            error = health.get("error")
            if isinstance(error, dict) and "loading model" in error.get("message", "").lower():
                return None, "loading"
        if isinstance(health, dict) and health.get("loading") is True:
            return None, "loading"
    except (OSError, ValueError, http.client.HTTPException):
        pass
    return None, "unavailable"


def normalize_slot(row):
    keys = ("id", "id_task", "is_processing", "state", "request_id")
    reduced = {k: row[k] for k in keys if k in row}
    count = row.get("generated")
    if type(count) is int and count >= 0:
        reduced["generated"] = count
    tokens = row.get("next_token")
    if isinstance(tokens, list) and tokens and isinstance(tokens[0], dict):
        reduced["next_token"] = [{"n_decoded": tokens[0].get("n_decoded")}]
    return reduced


def get_running(base, headers=None):
    code, body = request_json(base, "/running", headers)
    if code != 200 or not isinstance(body, dict) or not isinstance(body.get("running"), list):
        raise ValueError("runtime inventory unavailable")
    return [r for r in body["running"] if isinstance(r, dict) and isinstance(r.get("model"), str)]


def row_for_swap(model, gpu, headers=None):
    row = {"model": model["model"], "allocation": gpu, "id": model["model"], "managed": True,
           "state": TRANSITIONS.get(model.get("state"), "unavailable")}
    if model.get("state") == "ready":
        try:
            base = loopback_backend(model.get("proxy", ""))
            row["id"] = base + "/" + model["model"]
            row["slots"], row["state"] = backend_sample(base, headers)
        except ValueError:
            pass
    return row


def local_sample():
    metadata = status()
    runtimes = metadata.pop("llama_swap_running")
    by_port = {s["port"]:s for s in metadata.pop("servers") if s["port"]}
    rows = []
    for runtime in runtimes or []:
        if runtime["model"] in RETIRED:
            continue
        try:
            port = urlparse(runtime.get("proxy", "")).port
        except ValueError:
            port = None
        server = by_port.pop(port, None)
        row = row_for_swap(runtime, allocation(server))
        if server:
            row["id"] += f"/{server['pid']}/{server['since']}"
            row.update(model=server.get("model_identity") or runtime["model"],
                       alias=runtime["model"], backend=server["backend"],
                       model_file=server["model_file"], adapters=server["adapters"],
                       context=server["context"], fingerprint=server["fingerprint"],
                       gpu_mib=server["gpu_mib"], pid=server["pid"], port=server["port"])
        rows.append(row)
    for port, server in by_port.items():
        if server["managed_by_llama_swap"]:
            # /running owns managed lifecycle, including its transient states.
            continue
        slots, state = backend_sample(f"http://127.0.0.1:{port}")
        rows.append({"id": f"{port}/{server['pid']}/{server['since']}",
                     "model": server.get("model_identity") or server["alias"] or f"port {port}",
                     "alias": server["alias"], "backend": server["backend"],
                     "model_file": server["model_file"], "adapters": server["adapters"],
                     "context": server["context"], "fingerprint": server["fingerprint"],
                     "gpu_mib": server["gpu_mib"], "pid": server["pid"], "port": server["port"],
                     "allocation": allocation(server), "slots": slots, "state": state,
                     "managed": False})
    return "online" if runtimes is not None else "unavailable", rows, metadata["gpus"]


def allocation(server):
    if server and server["gpu_mib"]:
        return " + ".join(f"GPU {i}" for i in sorted(server["gpu_mib"]) if i >= 0) or "GPU unknown"
    if server and server["cpu_only"]:
        return "CPU"
    return "Allocation unavailable"


def mac_sample():
    worker = registry_machine("mac-air")["worker"]
    origin = worker["base_url"].removesuffix("/v1")
    code, body = request_json(origin, "/v1/models")
    if code in (502, 503):
        return "online", [{"id": "mac-air/qualified-worker", "model": "No model loaded",
                           "configured_model": worker["model"], "allocation": "Apple Silicon / Metal",
                           "state": "offline", "managed": False}], []
    if code != 200 or not isinstance(body, dict):
        return "unavailable", [], []
    ids = [row["id"] for row in body.get("data", []) if isinstance(row.get("id"), str)]
    if not ids:
        return "online", [{"id": "mac-air/qualified-worker", "model": "No model loaded",
                           "configured_model": worker["model"], "allocation": "Apple Silicon / Metal",
                           "state": "unloaded", "managed": False}], []
    if len(ids) != 1:
        return "unavailable", [], []
    identity = ids[0]
    expected = identity == worker["model"] or identity.endswith("/" + worker.get("loaded_file", ""))
    slots, state = backend_sample(origin)
    return "online", [{
        "id": identity, "model": worker["model"] if expected else os.path.basename(identity),
        "allocation": "Apple GPU / Metal" if expected else "Allocation unavailable",
        "slots": slots, "state": state, "managed": False,
    }], []


def publish(host, sample, oldest=None):
    now = time.monotonic()
    wall_now = time.time()
    health, rows, gpus = sample
    storage_rows = []
    with LOCK:
        previous = SNAPSHOTS.get(host)
        history = previous["counters"] if previous and 0 <= now - previous["at"] <= STALE else {}
        counters, models = {}, []
        for row in rows:
            row = dict(row)
            slots = row.pop("slots", None)
            identity = row.pop("id", None)
            if identity is None:
                continue
            if row["model"] in RETIRED:
                continue
            rate = row.get("rate")
            if row["state"] is None:
                delta = measured_output_delta(slots, history.get(identity, {}), now)
                row["state"], rate, counters[identity] = phases(slots, history.get(identity, {}), now)
            else:
                delta = None
            if row["state"] == "idle":
                rate = 0.0
            active_requests = sum(slot_state(slot)[1] in ("prefill", "generating") for slot in slots
                                  if isinstance(slot, dict)) if isinstance(slots, list) else None
            row["rate_label"] = rate_label(rate, row["state"])
            row["telemetry_at"] = wall_now
            row["config_fingerprint"] = row.get("fingerprint") or "unknown"
            row["device"] = physical_device(host, row)
            row["active_requests"] = active_requests
            lane = f"{host}:{row.get('port') or row.get('alias') or row['device']}"
            if REQUESTS is not None:
                try:
                    REQUESTS.observe(host, row["device"], lane, row["model"],
                                     row["config_fingerprint"], str(identity), slots, wall_now)
                    last = REQUESTS.latest_config(host, row["device"], lane, row["model"],
                                                  row["config_fingerprint"])
                    counts = REQUESTS.counts(host, row["device"], lane, row["model"],
                                             row["config_fingerprint"], str(identity))
                    row["requests_completed"] = counts["completed"]
                    row["requests_failed"] = counts["failed"]
                    if last:
                        row["last_run_average_tps"] = last["last_run_average_tps"]
                        row["last_run_basis"] = last["basis"]
                        row["last_active_at"] = last["last_active"]
                        row["generated_tokens"] = last["generated_tokens"]
                    if delta is not None and delta > 0:
                        row["last_active_at"] = wall_now
                except Exception:
                    pass
            models.append({**row, "id": identity, "rate": rate})
            storage_rows.append({"host": host, "device": row["device"], "lane": lane,
                                 "model": row["model"], "config": row["config_fingerprint"],
                                 "session": str(identity), "ts": wall_now, "state": row["state"],
                                 "role": "infrastructure" if host == "5090fe" and row["device"] == "CPU" else "engineering",
                                 "tps": 0.0 if row["state"] == "idle" else rate,
                                 "output_delta": delta, "active_requests": active_requests,
                                 "queued_requests": None})
        SNAPSHOTS[host] = {"at": oldest if oldest is not None else now,
                           "health": health, "models": models, "gpus": gpus, "counters": counters}
        record_trend(host, health, models, gpus, wall_now)
    if STORE is not None and storage_rows:
        global STORAGE_ERROR
        try:
            STORE.ingest(storage_rows)
            STORAGE_ERROR = None
        except Exception as error:
            STORAGE_ERROR = type(error).__name__


def poll(host, sample):
    while True:
        start = time.monotonic()
        try:
            result = sample()
        except (ConnectionRefusedError, TimeoutError, socket.gaierror):
            result = ("offline", [], [])
        except Exception:
            result = ("unavailable", [], [])
        publish(host, result, start)
        time.sleep(max(0.05, INTERVAL - (time.monotonic() - start)))


def disconnected_mini(machine):
    """Distinguish a missing endpoint from an SSH/telemetry-path failure."""
    try:
        origin = machine["worker"]["base_url"].removesuffix("/v1")
        request_json(origin, "/health")
    except (ConnectionRefusedError, TimeoutError, socket.gaierror, ConnectionResetError):
        return "offline", [], []
    except (OSError, ValueError, http.client.HTTPException):
        pass
    return "unavailable", [], []


def poll_mini():
    """One SSH reader using the existing MagicDNS route, with bounded reconnects."""
    while True:
        try:
            machine = registry_machine("mini-pc")
            probe = Path(__file__).with_name("fleet-mini-probe.py").read_bytes()
            blob = base64.b64encode(probe).decode("ascii")
            cmd = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=2",
                   "-o", "ServerAliveInterval=2", "-o", "ServerAliveCountMax=2",
                   "-o", f"HostName={machine['fqdn']}", "herdr-mini-pc",
                   f"""python -c "exec(__import__('base64').b64decode('{blob}'))" """]
            with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
                buffer = b""
                try:
                    while select.select([proc.stdout], [], [], STALE)[0]:
                        chunk = os.read(proc.stdout.fileno(), 16384)
                        received = time.monotonic()
                        if not chunk:
                            break
                        buffer += chunk
                        if len(buffer) > 65536:
                            raise ValueError("oversized Mini telemetry")
                        lines = buffer.split(b"\n")
                        buffer = lines.pop()
                        if lines:
                            duration, captured_at, result = json.loads(lines[-1])
                            delay = time.time() - captured_at
                            if (not math.isfinite(duration) or not 0 <= duration <= STALE or
                                    not math.isfinite(delay) or not -0.5 <= delay <= STALE):
                                publish("mini-pc", ("unavailable", [], []))
                                continue
                            publish("mini-pc", result, received - duration - max(delay, 0))
                finally:
                    if proc.poll() is None:
                        proc.kill()
                proc.wait(timeout=1)
                publish("mini-pc", disconnected_mini(machine))
        except Exception:
            publish("mini-pc", ("unavailable", [], []))
        time.sleep(3)


WINDOWS = {60, 300, 900, 3600, 21600, 86400}


def fleet_payload(window=300):
    if window not in WINDOWS:
        raise ValueError("invalid observation window")
    resolution = 0 if window <= 900 else 60 if window <= 21600 else 300
    now = time.monotonic()
    wall_now = time.time()
    hosts = []
    with LOCK:
        for key, (label, hardware) in HOSTS.items():
            snap = SNAPSHOTS.get(key)
            age = now - snap["at"] if snap else None
            fresh = age is not None and 0 <= age <= STALE
            gpus = [dict(g, power_max_observed_w=POWER_MAX.get(f"{key}:{g.get('index')}"))
                    for g in (snap["gpus"] if fresh else [])]
            hosts.append({"key": key, "label": label, "hardware": hardware,
                          "health": snap["health"] if fresh else "unavailable",
                          "models": snap["models"] if fresh else [],
                          "gpus": gpus,
                          "trend": trend_snapshot(key, wall_now, fresh)})
    summary = {}
    combined = []
    if STORE is not None:
        rows = STORE.history(wall_now-window, wall_now+0.001, resolution)
        series = {}
        aligned = {}
        for item in rows:
            host = item["host"]
            key = "/".join((item["lane"], item["model"], item["config"], item["session"]))
            ts = item["ts_ms"]/1000 if resolution == 0 else item["bucket"]*resolution
            rate = item["tps"] if resolution == 0 else (
                item["tps_sum"]/item["valid_samples"] if item["valid_samples"] else None)
            state = item.get("state", "historical")
            series.setdefault(host, {}).setdefault(key, {"name": item["model"], "device": item["device"],
                                                       "bucket_seconds": resolution or 1,
                                                       "points": []})["points"].append([ts, rate, state])
            if rate is not None:
                bucket = int(ts) if resolution == 0 else ts
                aligned.setdefault(bucket, {})[item["lane"]] = rate
        for host in hosts:
            host["trend"] = {"models": series.get(host["key"], {}),
                             "stale": host["health"] != "online"}
        combined = [[ts, round(sum(lanes.values()), 2)] for ts, lanes in sorted(aligned.items())]
        configured_devices = (("5090fe", "RTX 5090 GPU 0"), ("5090fe", "RTX 5090 GPU 1"),
                              ("mini-pc", "GTX 1080 Ti"), ("mac-air", "Metal"))
        configured_lanes = []
        for host_key, device in configured_devices:
            host = next(h for h in hosts if h["key"] == host_key)
            model = next((m for m in host["models"] if m["device"] == device), None)
            lane = f"{host_key}:{model.get('port') or model.get('alias') or device}" if model else f"{host_key}:{device}"
            configured_lanes.append((host_key, device, lane))
        measured = STORE.summary(wall_now-window, wall_now+0.001, now=wall_now,
                                 configured_lanes=configured_lanes)
        known_hosts = sum(host["health"] == "online" for host in hosts)
        active_workers = sum(m["state"] == "generating" for host in hosts for m in host["models"]
                             if not (host["key"] == "5090fe" and m["device"] == "CPU"))
        loaded_models = sum(m["state"] in ("generating", "prefill", "idle", "loaded")
                            for host in hosts for m in host["models"])
        summary = {"current_tps": measured["current_tps"],
                   "engineering_tps": measured["current_engineering_tps"],
                   "average_tps": measured["effective_wall_tps"],
                   "peak_tps": measured["peak_aligned_tps"],
                   "total_output_tokens": measured["output_tokens"],
                   "active_workers": active_workers, "configured_workers": 4,
                   "loaded_models": loaded_models,
                   "active_requests": measured["active_requests"],
                   "queued_requests": measured["queued_requests"],
                   "reporting_hosts": known_hosts, "configured_hosts": len(HOSTS),
                   "coverage": measured["coverage"],
                   "incomplete_data": measured["incomplete_data"],
                   "health": "partial" if measured["incomplete_data"] or STORAGE_ERROR else "healthy",
                   "storage_error": STORAGE_ERROR}
    return {"hosts": hosts, "now": wall_now, "summary": summary,
            "combined_trend": {"points": combined, "bucket_seconds": resolution or 1}, "active": [
        {"host": host["label"], "model": row["model"], "allocation": row["allocation"],
         "rate": row["rate"]}
        for host in hosts for row in host["models"] if row["state"] == "generating" and row["rate"] is not None
    ]}

PAGE = Path(__file__).with_name("fleet_ui.html").read_text(encoding="utf-8")

INJECT_JS = r"""(function(){
const LABEL="What's really running";
let panel=null, open=/[?&]reality\b/.test(location.search);
function links(){return [...document.querySelectorAll('a')].filter(a=>/^(Activity|Playground|Models|Logs|Performance|Hardware)/.test(a.textContent.trim()));}
function ensureTab(){
  if(document.getElementById('reality-tab'))return;
  const hw=links().find(a=>a.textContent.trim().startsWith('Hardware'));if(!hw)return;
  const t=hw.cloneNode(true);t.id='reality-tab';t.setAttribute('href','#/');
  const sp=[...t.querySelectorAll('span')].find(s=>s.textContent.trim()==='Hardware');if(sp)sp.textContent=LABEL;
  t.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();open=true;sync();},true);
  hw.parentNode.insertBefore(t,hw.nextSibling);
}
function area(){
  const a=links()[0];if(!a)return 256;let el=a;
  while(el&&el.parentElement){const r=el.getBoundingClientRect();if(r.height>innerHeight*0.8&&r.width<420)break;el=el.parentElement;}
  return Math.round((el||a).getBoundingClientRect().right);
}
function sync(){
  ensureTab();
  if(open&&!panel){
    panel=document.createElement('div');panel.id='reality-panel';
    panel.style.cssText='position:fixed;top:0;right:0;bottom:0;left:'+area()+'px;z-index:50;background:Canvas';
    panel.innerHTML='<iframe src="/_reality/" style="border:0;width:100%;height:100%"></iframe>';
    document.body.appendChild(panel);
  }else if(!open&&panel){panel.remove();panel=null;}
  const t=document.getElementById('reality-tab');if(t)t.style.fontWeight=open?'600':'';
}
document.addEventListener('click',e=>{
  const a=e.target.closest&&e.target.closest('a');
  if(open&&a&&a.id!=='reality-tab'&&a.closest('nav,aside,[data-sidebar],ul,div')){open=false;setTimeout(sync,0);}
},true);
new MutationObserver(()=>{if(!document.getElementById('reality-tab'))sync();}).observe(document.documentElement,{childList:true,subtree:true});
const retired=__RETIRED__;
const styles=document.createElement('style');
styles.textContent=retired.map(model=>'li:has(> a[href="#/models/'+CSS.escape(model)+'"])').join(',')+
  '{display:none!important}';
document.head.appendChild(styles);
sync();
})();""".replace("__RETIRED__", json.dumps(RETIRED))

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    def log_message(self, *a): pass
    def _send(self, code, body, ctype):
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store")
        self.end_headers(); self.wfile.write(body)
    def do_GET(self): self.handle_any()
    do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_HEAD = do_GET
    def handle_any(self):
        p = self.path.split("?")[0]
        if p in ("/_reality/tps", "/_reality/status"):
            if self.command != "GET":
                return self._send(405, b"GET required", "text/plain")
            try:
                window = int(parse_qs(urlparse(self.path).query).get("window", ["300"])[0])
                data = fleet_payload(window)
            except (ValueError, IndexError):
                return self._send(400, b"invalid observation window", "text/plain")
            if p.endswith("/tps"):
                data = {"active": data["active"]}
            return self._send(200, json.dumps(data).encode(), "application/json")
        if p in ("/_reality", "/_reality/"):
            return self._send(200, PAGE.encode(), "text/html; charset=utf-8")
        if p == "/_reality/inject.js":
            return self._send(200, INJECT_JS.encode(), "application/javascript")
        self.proxy()
    def proxy(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else None
        hdr = {k: v for k, v in self.headers.items() if k.lower() not in HOP and k.lower() not in ("host", "accept-encoding")}
        hdr["Host"] = "%s:%d" % UPSTREAM
        try:
            c = http.client.HTTPConnection(*UPSTREAM, timeout=3600)
            c.request(self.command, self.path, body=body, headers=hdr)
            r = c.getresponse()
        except Exception as e:
            return self._send(502, ("llama-swap unreachable: %s" % e).encode(), "text/plain")
        ctype = r.getheader("Content-Type", "")
        is_ui = ctype.startswith("text/html") and self.path.split("?")[0] in ("/ui", "/ui/", "/ui/index.html")
        self.send_response(r.status)
        for k, v in r.getheaders():
            if k.lower() not in HOP:
                self.send_header(k, v)
        if is_ui:
            data = r.read().decode("utf-8", "replace")
            tag = '<script src="/_reality/inject.js"></script>'
            data = data.replace("</body>", tag + "</body>", 1) if "</body>" in data else data + tag
            out = data.encode()
            self.send_header("Content-Length", str(len(out))); self.end_headers()
            if self.command != "HEAD": self.wfile.write(out)
            return
        self.end_headers()
        if self.command == "HEAD": return
        try:
            while True:
                chunk = r.read1(8192) if hasattr(r, "read1") else r.read(8192)
                if not chunk: break
                self.wfile.write(chunk); self.wfile.flush()
        except Exception:
            pass
        finally:
            c.close()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--status":
        print(json.dumps(status(), indent=2)); sys.exit(0)
    STORE = FleetStore(os.path.expanduser("~/.local/state/llama-swap-reality/fleet.sqlite"))
    REQUESTS = RequestTracker(os.path.expanduser("~/.local/state/llama-swap-reality/requests.sqlite"))
    def maintain_store():
        minutes = 0
        while True:
            try:
                STORE.compact()
                if minutes % 60 == 0:
                    STORE.prune()
                    REQUESTS.prune()
            except Exception:
                pass
            minutes += 1
            time.sleep(60)
    threading.Thread(target=maintain_store, daemon=True).start()
    for name, sample in (("5090fe", local_sample), ("mac-air", mac_sample)):
        threading.Thread(target=poll, args=(name, sample), daemon=True).start()
    threading.Thread(target=poll_mini, daemon=True).start()
    ThreadingHTTPServer(LISTEN, H).serve_forever()
