#!/usr/bin/env python3
"""llama-swap 'Reality' tab: front door on :18080 that proxies llama-swap (:8080) unchanged,
injects one extra sidebar tab, and serves /_reality/ (what is really running on GPUs/ports).
Read-only: never starts/stops anything."""
import json, os, re, subprocess, sys, time, http.client, hashlib, copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import math, select, socket, threading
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
        cgpath = open(f"/proc/{pid}/cgroup").read().strip().split("::")[-1]
        cg = cgpath.split("/")[-1]
        proc_status = open(f"/proc/{pid}/status").read()
        ppid = int(re.search(r"PPid:\s+(\d+)", proc_status).group(1))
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
    context = opt("-c", "--ctx-size", "--max-context")
    alias = opt("--alias", "-a")
    config_data = None
    # Basalt's HTTP wrapper owns the listener; its GPU child owns the allocation.
    config_path = opt("--config") if "serve.server" in args else None
    if config_path:
        try:
            config_data = json.loads(Path(config_path).read_text(encoding="utf-8"))
            port = int(config_data.get("server", {}).get("port") or 0) or port
            models = config_data.get("models", [])
            if len(models) == 1 and isinstance(models[0], dict):
                model_file = models[0].get("model") or model_file
                context = models[0].get("max-context") or context
                alias = models[0].get("alias") or alias
        except (OSError, ValueError, TypeError):
            pass
    adapters = []
    for flag in ("--lora", "--lora-scaled"):
        adapters.extend(os.path.basename(args[j + 1]) for j, arg in enumerate(args[:-1]) if arg == flag)
    config = {"model": model_file, "adapters": adapters,
              "context": context, "engine": os.path.basename(args[0]),
              "runtime": {flag: opt(flag) for flag in (
                  "--ple", "--mmproj", "--spec", "--spec-type", "--spec-draft-n-max",
                  "--cache-type-k", "--cache-type-v", "--device", "--gpu", "--gpu-layers",
                  "--batch-size", "--ubatch-size", "--parallel", "--max-running", "--kv")}}
    if config_data is not None:
        config["basalt_config_sha256"] = hashlib.sha256(
            json.dumps(config_data, sort_keys=True).encode()).hexdigest()
    fingerprint = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[:16]
    quantization = next((q for q in ("NVFP4", "IQ3_S", "PQ2_0", "Q4_K_M", "Q5_K_M", "Q8_0")
                         if model_file and q.lower() in os.path.basename(model_file).lower()), None)
    rss = re.search(r"VmRSS:\s+(\d+)", proc_status)
    group = Path("/sys/fs/cgroup") / cgpath.lstrip("/")
    def group_value(name):
        try:
            value = (group / name).read_text().strip()
            return int(value) if value.isdecimal() else None
        except OSError:
            return None
    try:
        events = dict(line.split() for line in (group / "memory.events").read_text().splitlines())
    except OSError:
        events = {}
    group_current = group_value("memory.current")
    group_peak = group_value("memory.peak")
    group_limit = group_value("memory.max")
    return {"pid": pid, "ppid": ppid, "unit": cg if cg.endswith(".service") else None,
            "cgroup": cg,
            "memory_mib": round(int(rss.group(1))/1024, 1) if rss else None,
            "cgroup_memory_mib": round(group_current/1048576, 1) if group_current is not None else None,
            "cgroup_peak_mib": round(group_peak/1048576, 1) if group_peak is not None else None,
            "cgroup_limit_mib": round(group_limit/1048576, 1) if group_limit is not None else None,
            "cgroup_oom_events": int(events.get("oom", 0)),
            "cgroup_oom_kills": int(events.get("oom_kill", 0)),
            "model_file": model_file, "alias": alias,
            "adapters": adapters, "context": config["context"], "quantization": quantization,
            "fingerprint": fingerprint,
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

HOST_CPU_LAST = None
HOST_RESOURCES = {}

def local_host_resources():
    global HOST_CPU_LAST
    try:
        cpu = [int(x) for x in Path("/proc/stat").read_text().splitlines()[0].split()[1:]]
        total, idle = sum(cpu), cpu[3] + cpu[4]
        usage = None
        if HOST_CPU_LAST and total > HOST_CPU_LAST[0]:
            usage = round(100 * (1 - (idle-HOST_CPU_LAST[1])/(total-HOST_CPU_LAST[0])), 1)
        HOST_CPU_LAST = total, idle
        mem = {key: int(value.split()[0]) for key,value in
               (line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())}
        disk = os.statvfs(os.path.expanduser("~"))
        used = 100 * (1 - disk.f_bavail/disk.f_blocks) if disk.f_blocks else None
        return {"cpu_util": usage, "memory_total_mib": round(mem["MemTotal"]/1024, 1),
                "memory_available_mib": round(mem["MemAvailable"]/1024, 1),
                "swap_used_mib": round((mem["SwapTotal"]-mem["SwapFree"])/1024, 1),
                "storage_used_pct": round(used, 1) if used is not None else None,
                "uptime_s": int(float(Path("/proc/uptime").read_text().split()[0]))}
    except (OSError, ValueError, KeyError, IndexError):
        return {}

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
    for line in run(["nvidia-smi", "--query-gpu=index,uuid,name,memory.used,memory.free,memory.total,utilization.gpu,utilization.memory,power.draw,power.limit,temperature.gpu,clocks.current.graphics,clocks.current.memory,pcie.link.gen.current,pcie.link.width.current",
                     "--format=csv,noheader,nounits"]).strip().splitlines():
        p = [x.strip() for x in line.split(",")]
        if len(p) >= 15:
            uuid2idx[p[1]] = int(p[0])
            fl = lambda v: round(float(v), 1) if re.match(r"^[0-9.]+$", v) else None
            gpus.append({"index": int(p[0]), "uuid": p[1], "name": p[2], "used_mib": int(p[3]),
                         "free_mib": int(p[4]), "total_mib": int(p[5]), "util": int(p[6]),
                         "memory_util": fl(p[7]), "power_w": fl(p[8]), "power_limit_w": fl(p[9]),
                         "temp_c": fl(p[10]), "core_clock_mhz": fl(p[11]), "memory_clock_mhz": fl(p[12]),
                         "pcie_gen": fl(p[13]), "pcie_width": fl(p[14])})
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
    for pid, info in infos.items():
        if info.get("port") or info.get("memory_mib") is None:
            continue
        owner = next((a for a in ancestors(pid) if a in infos and infos[a].get("port")), None)
        if owner is not None and infos[owner].get("memory_mib") is not None:
            infos[owner]["memory_mib"] += info["memory_mib"]
    attributed = attribute_gpu(infos, gpu_mem)
    for gpu in gpus:
        idx = gpu["index"]
        gpu["compute_processes"] = []
        for compute_pid, allocations in gpu_mem.items():
            if idx not in allocations:
                continue
            owner = next((a for a in [compute_pid] + ancestors(compute_pid)
                          if a in infos and infos[a].get("port")), None)
            server = infos.get(owner) if owner is not None else None
            gpu["compute_processes"].append({"pid": compute_pid,
                                              "used_mib": allocations[idx],
                                              "server_pid": owner,
                                              "model": os.path.basename(server["model_file"] or "") if server else None})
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
    return {"time": time.time(), "gpus": gpus, "servers": servers,
            "host_resources": local_host_resources(), "llama_swap_running": running,
            "summary": f"{gpu_users} model server(s) on GPU; llama-swap reports {0 if running is None else len(running)} running"}

# No polling goes through llama-swap's model-selecting proxy.
SLOTS = "/slots?metrics_only=1"
STALE = 2.5
INTERVAL = 0.4
LOCK = threading.Lock()
SNAPSHOTS = {}
KNOWN_DEVICE = {}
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
MAINTENANCE_ERROR = None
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
    if STORE is None:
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


def slot_measurement_incomplete(slot):
    if not isinstance(slot, dict):
        return True
    sid, phase, task, count = slot_state(slot)
    return phase is None or (phase == "generating" and
                             (sid is None or task is None or type(count) is not int))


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
    duration = row.get("decode_duration_s")
    if isinstance(duration, (int, float)) and not isinstance(duration, bool) and math.isfinite(duration) and duration > 0:
        reduced["decode_duration_s"] = duration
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
    HOST_RESOURCES["5090fe"] = metadata.pop("host_resources", {})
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
                       context_window=server["context"], quantization=server["quantization"],
                       fingerprint=server["fingerprint"],
                       gpu_mib=server["gpu_mib"], pid=server["pid"], port=server["port"],
                       memory_mib=server["memory_mib"], cgroup_memory_mib=server["cgroup_memory_mib"],
                       cgroup_peak_mib=server["cgroup_peak_mib"], cgroup_limit_mib=server["cgroup_limit_mib"],
                       cgroup_oom_events=server["cgroup_oom_events"], cgroup_oom_kills=server["cgroup_oom_kills"])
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
                     "context_window": server["context"], "quantization": server["quantization"],
                     "fingerprint": server["fingerprint"],
                     "gpu_mib": server["gpu_mib"], "pid": server["pid"], "port": server["port"],
                     "memory_mib": server["memory_mib"],
                     "cgroup_memory_mib": server["cgroup_memory_mib"],
                     "cgroup_peak_mib": server["cgroup_peak_mib"],
                     "cgroup_limit_mib": server["cgroup_limit_mib"],
                     "cgroup_oom_events": server["cgroup_oom_events"],
                     "cgroup_oom_kills": server["cgroup_oom_kills"],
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
    observed = HOST_RESOURCES.get("mac-air", {})
    observed = observed if time.time()-observed.get("telemetry_at", 0) <= 10 else {}
    other = {"backend": "legacy llama.cpp endpoint (unadmitted)",
             "observed_backend": "Ollama (unadmitted)" if observed.get("ollama_online") else None,
             "observed_backend_models": observed.get("ollama_loaded_models")}
    absent_model = "No qualified model loaded"
    code, body = request_json(origin, "/v1/models")
    if code in (502, 503):
        return "online", [{"id": "mac-air/qualified-worker", "model": absent_model,
                           "configured_model": worker["model"], "allocation": "Apple Silicon / Metal",
                           "state": "offline", "managed": False, **other}], []
    if code != 200 or not isinstance(body, dict):
        return "unavailable", [], []
    ids = [row["id"] for row in body.get("data", []) if isinstance(row.get("id"), str)]
    if not ids:
        return "online", [{"id": "mac-air/qualified-worker", "model": absent_model,
                           "configured_model": worker["model"], "allocation": "Apple Silicon / Metal",
                           "state": "unloaded", "managed": False, **other}], []
    if len(ids) != 1:
        return "unavailable", [], []
    identity = ids[0]
    expected = identity == worker["model"] or identity.endswith("/" + worker.get("loaded_file", ""))
    slots, state = backend_sample(origin)
    session = observed.get("inference_session")
    return "online", [{
        "id": identity + "/" + session if session else identity,
        "request_session_verified": False,
        "process_session_observed": bool(session),
        "model": worker["model"] if expected else os.path.basename(identity),
        "allocation": "Apple GPU / Metal" if expected else "Allocation unavailable",
        "slots": slots, "state": state, "managed": False, **other,
    }], []


def publish(host, sample, oldest=None):
    now = time.monotonic()
    wall_now = time.time()
    sample_at = oldest if oldest is not None else now
    sample_wall = wall_now - max(0.0, now - sample_at)
    health, rows, gpus, *resources = sample
    if resources and isinstance(resources[0], dict):
        HOST_RESOURCES[host] = resources[0]
    storage_rows = []
    request_jobs = []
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
            slot_partial = isinstance(slots, list) and (
                not slots or any(slot_measurement_incomplete(slot) for slot in slots))
            active_requests = (sum(slot_state(slot)[1] in ("prefill", "generating") for slot in slots)
                               if isinstance(slots, list) and not slot_partial else None)
            if slot_partial:
                # A known slot cannot establish the complete lane's rate or
                # accepted token delta while another slot is unmeasured.
                rate, delta = None, None
                counters[identity] = {}
            row["slot_partial"] = slot_partial
            row["rate_label"] = rate_label(rate, row["state"])
            row["telemetry_at"] = sample_wall
            row["config_fingerprint"] = row.get("fingerprint") or "unknown"
            device = physical_device(host, row)
            if device == "unattributed" and (host, identity) in KNOWN_DEVICE:
                device = KNOWN_DEVICE[(host, identity)]
                row["attribution_stale"] = True
            elif device != "unattributed":
                KNOWN_DEVICE[(host, identity)] = device
            row["device"] = device
            row["active_requests"] = active_requests
            lane = f"{host}:{row.get('port') or row.get('alias') or row['device']}"
            # The separate Mac process probe cannot prove the PID belongs to
            # this exact slot sample. Defer Mac request accounting until a
            # synchronized backend adapter is qualified.
            if REQUESTS is not None and host != "mac-air":
                request_jobs.append(((host, row["device"], lane, row["model"],
                                      row["config_fingerprint"], str(identity)), slots,
                                     identity, delta))
            models.append({**row, "id": identity, "rate": rate})
            storage_rows.append({"host": host, "device": row["device"], "lane": lane,
                                 "model": row["model"], "config": row["config_fingerprint"],
                                 "session": str(identity), "ts": sample_wall, "state": row["state"],
                                 "role": "infrastructure" if host == "5090fe" and row["device"] == "CPU" else "engineering",
                                 "tps": 0.0 if row["state"] == "idle" else rate,
                                 "output_delta": delta, "active_requests": active_requests,
                                 "queued_requests": None})
        SNAPSHOTS[host] = {"at": sample_at,
                           "health": health, "models": models, "gpus": gpus, "counters": counters}
        live_ids = {m["id"] for m in models}
        for key in list(KNOWN_DEVICE):
            if key[0] == host and key[1] not in live_ids:
                del KNOWN_DEVICE[key]
        record_trend(host, health, models, gpus, sample_wall)
    if STORE is not None and storage_rows:
        global STORAGE_ERROR
        try:
            STORE.ingest(storage_rows)
            STORAGE_ERROR = None
        except Exception as error:
            STORAGE_ERROR = type(error).__name__
    for key, slots, identity, delta in request_jobs:
        try:
            REQUESTS.observe(*key, slots, sample_wall)
            last = REQUESTS.latest_config(*key[:5])
            counts = REQUESTS.counts(*key)
            with LOCK:
                snap = SNAPSHOTS.get(host)
                model = next((m for m in snap["models"] if m["id"] == identity), None) if snap else None
                if model is None:
                    continue
                model["requests_completed"] = counts["completed"]
                model["requests_failed"] = counts["failed"]
                if last:
                    model["last_run_average_tps"] = last["last_run_average_tps"]
                    model["last_run_basis"] = last["basis"]
                    model["last_active_at"] = last["last_active"]
                    model["generated_tokens"] = last["generated_tokens"]
                    model["observed_tokens"] = last["observed_tokens"]
                if delta is not None and delta > 0:
                    model["last_active_at"] = sample_wall
        except Exception:
            continue


def poll(host, sample):
    while True:
        start = time.monotonic()
        try:
            result = sample()
        except (ConnectionRefusedError, TimeoutError, socket.gaierror):
            result = ("offline", [], [])
        except Exception:
            result = ("unavailable", [], [])
        try:
            publish(host, result, start)
        except Exception:
            publish(host, ("unavailable", [], []), start)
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
            cmd = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=2",
                   "-o", "ServerAliveInterval=2", "-o", "ServerAliveCountMax=2",
                   "-o", f"HostName={machine['fqdn']}", "herdr-mini-pc",
                   "python -u -"]
            with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL) as proc:
                proc.stdin.write(probe)
                proc.stdin.close()
                buffer = b""
                try:
                    while select.select([proc.stdout], [], [], 6.0)[0]:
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
                            # Discovery may include a slow Windows CIM identity scan;
                            # slot counters are read last, immediately before capture.
                            if (not math.isfinite(duration) or not 0 <= duration <= 6 or
                                    not math.isfinite(delay) or not -3 <= delay <= 6):
                                publish("mini-pc", ("unavailable", [], []))
                                continue
                            publish("mini-pc", result, received - min(duration, 0.65) - max(delay, 0))
                finally:
                    if proc.poll() is None:
                        proc.kill()
                proc.wait(timeout=1)
                publish("mini-pc", disconnected_mini(machine))
        except Exception:
            publish("mini-pc", ("unavailable", [], []))
        time.sleep(3)


def poll_mac_resources():
    """Collect native Apple host memory without treating unified memory as VRAM."""
    probe = Path(__file__).with_name("fleet-mac-probe.py").read_bytes()
    while True:
        try:
            cmd = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=2",
                   "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=2",
                   "herdr-mac-air", "python3 -u -"]
            with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL) as proc:
                proc.stdin.write(probe)
                proc.stdin.close()
                try:
                    while select.select([proc.stdout], [], [], 12)[0]:
                        line = proc.stdout.readline(4096)
                        if not line:
                            break
                        data = json.loads(line)
                        age = time.time()-data.get("telemetry_at", 0)
                        if -3 <= age <= 10:
                            HOST_RESOURCES["mac-air"] = data
                finally:
                    if proc.poll() is None:
                        proc.kill()
                proc.wait(timeout=1)
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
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
            stale = age is not None and STALE < age <= 15 and snap["health"] == "online"
            models = copy.deepcopy(snap["models"]) if fresh or stale else []
            if stale:
                for model in models:
                    model["last_known_state"] = model["state"]
                    model["state"] = "stale"
                    model["rate"] = None
                    model["rate_label"] = "Telemetry stale"
                    model["active_requests"] = None
                    model["queued_requests"] = None
            gpus = [dict(g, power_max_observed_w=POWER_MAX.get(f"{key}:{g.get('index')}"))
                    for g in (snap["gpus"] if fresh or stale else [])]
            if stale:
                for gpu in gpus:
                    gpu["stale"] = True
                    for field in ("util", "memory_util", "power_w", "temp_c", "core_clock_mhz", "memory_clock_mhz"):
                        gpu[field] = None
            hosts.append({"key": key, "label": label, "hardware": hardware,
                          "health": snap["health"] if fresh else "stale" if stale else "unavailable",
                          "telemetry_age_s": round(age, 2) if age is not None else None,
                          "models": models,
                          "gpus": gpus,
                          "trend": trend_snapshot(key, wall_now, fresh) if STORE is None
                                   else {"models": {}, "stale": not fresh},
                          **(HOST_RESOURCES.get(key, {}) if fresh and
                             wall_now-HOST_RESOURCES.get(key, {}).get("telemetry_at", wall_now) <= 10 else {})})
    summary = {}
    combined = []
    if STORE is not None:
        rows = STORE.history(wall_now-window, wall_now+0.001, resolution)
        series = {}
        aligned = {}
        model_window = {}
        start = wall_now-window
        first_full_bucket = math.ceil(start/resolution) if resolution else None
        def add_window_stat(item, item_resolution):
            identity = (item["host"], item["lane"], item["model"], item["config"], item["session"])
            stat = model_window.setdefault(identity, {"tokens": 0, "known": False, "peak": None})
            token_delta = item.get("output_delta") if item_resolution == 0 else item.get("token_count")
            if token_delta is not None:
                stat["tokens"] += token_delta
                stat["known"] = True
            measured_peak = item.get("tps") if item_resolution == 0 else item.get("tps_peak")
            if measured_peak is not None:
                stat["peak"] = max(stat["peak"] or 0, measured_peak)
        for item in rows:
            host = item["host"]
            key = "/".join((item["lane"], item["model"], item["config"], item["session"]))
            ts = item["ts_ms"]/1000 if resolution == 0 else item["bucket"]*resolution
            rate = item["tps"] if resolution == 0 else (
                item["tps_sum"]/item["valid_samples"] if item["valid_samples"] else None)
            state = item.get("state", "historical")
            if resolution == 0 or item["bucket"] >= first_full_bucket:
                add_window_stat(item, resolution)
            series.setdefault(host, {}).setdefault(key, {"name": item["model"], "device": item["device"],
                                                       "config": item["config"], "lane": item["lane"],
                                                       "session": item["session"],
                                                       "bucket_seconds": resolution or 1,
                                                       "points": []})["points"].append([ts, rate, state])
            if rate is not None:
                bucket = int(ts) if resolution == 0 else ts
                aligned.setdefault(bucket, {})[item["lane"]] = rate
        if resolution and first_full_bucket*resolution > start:
            for item in STORE.history(start, min(wall_now+0.001, first_full_bucket*resolution), 0):
                add_window_stat(item, 0)
        for host in hosts:
            host["trend"] = {"models": series.get(host["key"], {}),
                             "stale": host["health"] != "online"}
            for lane_series in host["trend"]["models"].values():
                stat = model_window.get((host["key"], lane_series["lane"], lane_series["name"],
                                         lane_series["config"], lane_series["session"]))
                if stat:
                    lane_series["average_tps"] = stat["tokens"]/window if stat["known"] else None
                    lane_series["peak_tps"] = stat["peak"]
            for model in host["models"]:
                lane = f"{host['key']}:{model.get('port') or model.get('alias') or model['device']}"
                stat = model_window.get((host["key"], lane, model["model"],
                                         model.get("config_fingerprint", "unknown"), str(model["id"])))
                if stat:
                    model["rolling_average_tps"] = stat["tokens"]/window if stat["known"] else None
                    model["rolling_basis"] = "effective wall interval" if stat["known"] else None
                    model["peak_tps"] = stat["peak"]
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
                                 freshness=STALE,
                                 configured_lanes=configured_lanes)
        known_hosts = sum(host["health"] == "online" for host in hosts)
        active_workers = sum(m["state"] == "generating" for host in hosts for m in host["models"]
                             if not (host["key"] == "5090fe" and m["device"] == "CPU"))
        loaded_models = sum(m["state"] in ("generating", "prefill", "idle", "loaded")
                            for host in hosts for m in host["models"])
        generating_models = sum(m["state"] == "generating" for host in hosts for m in host["models"])
        unknown_models = [(host, m) for host in hosts for m in host["models"]
                          if m["state"] in ("unavailable", "stale", "offline", "error")
                          or m.get("slot_partial")]
        models_partial = known_hosts < len(HOSTS) or bool(unknown_models)
        workers_partial = known_hosts < len(HOSTS) or any(
            not (host["key"] == "5090fe" and m["device"] == "CPU")
            for host, m in unknown_models)
        accelerator_util = [gpu["util"] for host in hosts if host["health"] == "online"
                            for gpu in host["gpus"] if isinstance(gpu.get("util"), (int, float))
                            and not isinstance(gpu["util"], bool) and math.isfinite(gpu["util"])]
        summary = {"current_tps": measured["current_tps"],
                   "engineering_tps": measured["current_engineering_tps"],
                   "average_tps": measured["effective_wall_tps"],
                   "peak_tps": measured["peak_aligned_tps"],
                   "total_output_tokens": measured["output_tokens"],
                   "active_workers": active_workers if known_hosts else None,
                   "active_workers_partial": workers_partial, "configured_workers": 4,
                   "loaded_models": loaded_models if known_hosts else None,
                   "loaded_models_partial": models_partial,
                   "generating_models": generating_models if known_hosts else None,
                   "generating_models_partial": models_partial,
                   "accelerator_util_pct": sum(accelerator_util)/len(accelerator_util) if accelerator_util else None,
                   "accelerator_util_coverage": len(accelerator_util)/4,
                   "active_requests": measured["active_requests"],
                   "active_requests_partial": measured["active_requests_partial"],
                   "queued_requests": measured["queued_requests"],
                   "queued_requests_partial": measured["queued_requests_partial"],
                   "reporting_hosts": known_hosts, "configured_hosts": len(HOSTS),
                   "coverage": measured["coverage"],
                   "incomplete_data": measured["incomplete_data"],
                   "health": "partial" if measured["incomplete_data"] or STORAGE_ERROR or MAINTENANCE_ERROR else "healthy",
                   "storage_error": STORAGE_ERROR or MAINTENANCE_ERROR}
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
        global MAINTENANCE_ERROR
        minutes = 0
        while True:
            try:
                STORE.compact()
                if minutes % 60 == 0:
                    STORE.prune()
                    REQUESTS.prune()
                MAINTENANCE_ERROR = None
            except Exception as error:
                MAINTENANCE_ERROR = "maintenance:" + type(error).__name__
            minutes += 1
            time.sleep(60)
    threading.Thread(target=maintain_store, daemon=True).start()
    for name, sample in (("5090fe", local_sample), ("mac-air", mac_sample)):
        threading.Thread(target=poll, args=(name, sample), daemon=True).start()
    threading.Thread(target=poll_mini, daemon=True).start()
    threading.Thread(target=poll_mac_resources, daemon=True).start()
    ThreadingHTTPServer(LISTEN, H).serve_forever()
