#!/usr/bin/env python3
"""llama-swap 'Reality' tab: front door on :18080 that proxies llama-swap (:8080) unchanged,
injects one extra sidebar tab, and serves /_reality/ (what is really running on GPUs/ports).
Read-only: never starts/stops anything."""
import json, os, re, subprocess, sys, time, http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import base64, math, select, socket, threading
from pathlib import Path
from urllib.parse import urlparse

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
    return {"pid": pid, "ppid": ppid, "unit": cg if cg.endswith(".service") else None,
            "model_file": opt("-m", "--model"), "alias": opt("--alias", "-a"),
            "port": int(opt("--port") or 0) or None, "cpu_only": opt("--device") == "none" or opt("-ngl", "--n-gpu-layers") == "0",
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
    return "serve.server" in args and any(a.endswith("/bin/basalt") for a in args)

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

def attribute_gpu(server_pids, gpu_by_pid):
    # Each GPU compute process counts once, under the model server that is it or one of its ancestors.
    out = {}
    for gp, per_gpu in gpu_by_pid.items():
        owner = gp if gp in server_pids else next((a for a in ancestors(gp) if a in server_pids), None)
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
            gpus.append({"index": int(p[0]), "name": p[2], "used_mib": int(p[3]), "total_mib": int(p[4]), "util": int(p[5]),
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
    attributed = attribute_gpu(set(infos), gpu_mem)
    for pid, i in infos.items():
        basalt = is_basalt_server(pid)
        managed = swap_pid in ancestors(pid) if swap_pid else False
        i["backend"] = "basalt" if basalt else "llama.cpp"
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
REGISTRY = os.path.expanduser("~/.hermes/registry/machines.json")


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
        rows.append(row)
    for port, server in by_port.items():
        if server["managed_by_llama_swap"]:
            # /running owns managed lifecycle, including its transient states.
            continue
        slots, state = backend_sample(f"http://127.0.0.1:{port}")
        rows.append({"id": f"{port}/{server['pid']}/{server['since']}",
                     "model": server["alias"] or os.path.basename(server["model_file"] or "") or f"port {port}",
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
    if code != 200 or not isinstance(body, dict):
        return "unavailable", [], []
    ids = [row["id"] for row in body.get("data", []) if isinstance(row.get("id"), str)]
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
    health, rows, gpus = sample
    with LOCK:
        previous = SNAPSHOTS.get(host)
        history = previous["counters"] if previous and 0 <= now - previous["at"] <= STALE else {}
        counters, models = {}, []
        for row in rows:
            row = dict(row)
            slots = row.pop("slots", None)
            identity = row.pop("id")
            if row["model"] in RETIRED:
                continue
            rate = None
            if row["state"] is None:
                row["state"], rate, counters[identity] = phases(slots, history.get(identity, {}), now)
            models.append({**row, "rate": rate})
        SNAPSHOTS[host] = {"at": oldest if oldest is not None else now,
                           "health": health, "models": models, "gpus": gpus, "counters": counters}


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
            probe = Path(__file__).with_name("mini-runtime-probe.py").read_bytes()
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


def fleet_payload():
    now = time.monotonic()
    hosts = []
    with LOCK:
        for key, (label, hardware) in HOSTS.items():
            snap = SNAPSHOTS.get(key)
            age = now - snap["at"] if snap else None
            fresh = age is not None and 0 <= age <= STALE
            hosts.append({"key": key, "label": label, "hardware": hardware,
                          "health": snap["health"] if fresh else "unavailable",
                          "models": snap["models"] if fresh else [],
                          "gpus": snap["gpus"] if fresh else []})
    return {"hosts": hosts, "active": [
        {"host": host["label"], "model": row["model"], "allocation": row["allocation"],
         "rate": row["rate"]}
        for host in hosts for row in host["models"] if row["rate"] is not None
    ]}

PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><title>What's really running</title>
<style>
:root{color-scheme:dark light}
body{margin:0;padding:20px;font:14px system-ui,sans-serif;background:#0f1115;color:#e6e6e6}
@media (prefers-color-scheme:light){body{background:#fafafa;color:#1a1a1a}.card{background:#fff!important;border-color:#ddd!important}}
h2{margin:0 0 4px}.sub{opacity:.65;margin-bottom:16px}
.card{border:1px solid #2a2f3a;background:#171a21;border-radius:10px;padding:14px 16px;margin-bottom:12px}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.name{font-weight:600;font-size:15px}
.pill{padding:2px 9px;border-radius:99px;font-size:12px;font-weight:600}
.ok{background:#14532d;color:#bbf7d0}.bad{background:#7f1d1d;color:#fecaca}.warn{background:#713f12;color:#fde68a}.mut{background:#2a2f3a;color:#cbd5e1}
.k{opacity:.6;min-width:92px;display:inline-block}.mono{font-family:ui-monospace,monospace;font-size:12.5px;word-break:break-all}
.bar{height:8px;background:#2a2f3a;border-radius:6px;overflow:hidden;margin:6px 0}.bar>div{height:100%;background:#4f8cff}
.tt{width:100%;border-collapse:collapse;margin-top:8px;font-size:13px}.tt th{text-align:left;opacity:.75;font-weight:500}.tt td,.tt th{padding:6px 12px 6px 0}
h3{margin:20px 0 8px}.empty{margin:8px 0 0;opacity:.8}
</style></head><body><h2>What's really running</h2><div class="sub" id="sum">Connecting to fleet telemetry…</div>
<section class="card"><div class="name">Tokens per second</div><div id="tpsStats" class="empty">Waiting for telemetry…</div></section>
<h3>What's Running</h3><div id="srv"></div><div id="gpus"></div>
<script>
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const gb=m=>(m/1024).toFixed(1)+' GB';
const states={idle:'Loaded · idle',prefill:'Prompt processing',generating:'Generating tokens',
  loading:'Loading',unloading:'Unloading',offline:'Offline',unavailable:'Telemetry unavailable',online:'Online'};
const by=id=>document.getElementById(id);
const table=(headers,rows)=>'<table class="tt"><thead><tr>'+headers.map(h=>'<th scope="col">'+esc(h)+'</th>').join('')+
  '</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
function render(d){
  by('sum').textContent=d.hosts.length ? 'Live fleet telemetry' : 'Telemetry unavailable';
  by('tpsStats').innerHTML=d.active.length ?
    table(['Host','GPU allocation','Model','Tokens/s'],d.active.map(a=>[a.host,a.allocation,a.model,a.rate.toFixed(1)])) :
    'No active token generation measured.';
  by('srv').innerHTML=d.hosts.map(h=>`<section class="card"><div class="row">
      <span class="name">${esc(h.label)}</span><span>${esc(h.hardware)}</span>
      <span class="pill ${h.health==='online'?'ok':h.health==='offline'?'bad':'warn'}">${esc(states[h.health])}</span></div>
      ${h.models.length?table(['Model','Allocation','Runtime state'],h.models.map(m=>[m.model,m.allocation,states[m.state]])):
        h.health==='online'?'<p class="empty">No loaded models.</p>':''}</section>`).join('');
  by('gpus').innerHTML=d.hosts.flatMap(h=>h.gpus.map(g=>`<div class="card"><div class="row">
    <span class="name">${esc(h.label)} · GPU ${esc(g.index)}</span><span>${esc(g.name)}</span>
    <span class="pill mut">${esc(g.util)}% load</span>
    <span class="pill mut">${g.power_w==null?'?':Math.round(g.power_w)} W</span>
    <span class="pill mut">${g.temp_c==null?'?':Math.round(g.temp_c)}&deg;C</span></div>
    <div class="bar"><div style="width:${100*g.used_mib/g.total_mib}%"></div></div>
    ${gb(g.used_mib)} / ${gb(g.total_mib)} memory</div>`)).join('');
}
async function tick(){
  try {
    const response=await fetch('/_reality/status',{cache:'no-store',signal:AbortSignal.timeout(900)});
    if(!response.ok)throw new Error(response.status);
    render(await response.json());
  } catch {
    render({hosts:[],active:[]});
  } finally {
    setTimeout(tick,350);
  }
}
tick();
</script></body></html>"""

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
            data = fleet_payload()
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
    for name, sample in (("5090fe", local_sample), ("mac-air", mac_sample)):
        threading.Thread(target=poll, args=(name, sample), daemon=True).start()
    threading.Thread(target=poll_mini, daemon=True).start()
    ThreadingHTTPServer(LISTEN, H).serve_forever()
