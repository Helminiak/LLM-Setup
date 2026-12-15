#!/usr/bin/env python3
"""Bounded corrected-budget OFEB-100 comparison (owner authorization 2026-12-15).

Uses the existing QwenGuard request path and its existing `alloc.py` allocator, with the
verified 2026-12-06/07 policy:
  * RESERVE_ANSWER=8192 (no tools), MIN_REASONING=256, MAX_REASONING=24576
  * no fixed completion ceiling (MAX_COMPLETION=None -> remaining context)
  * exact prompt token count from the engine (input_tokens on llama.cpp;
    apply-template + tokenize on Basalt, matching qwenguard.py)
  * client sends no max_tokens / reasoning_budget_tokens; the guard fills them.

Qualification-only QwenGuard servers are started on alternate ports with a separate
metrics directory. Production guards (:19097/:19098) are not touched. Temporary
capture proxies record the exact wire payloads forwarded to :19297 and :18999.
"""
import argparse
import concurrent.futures
import hashlib
import http.client
import http.server
import json
import os
import shutil
import socket
import socketserver
import subprocess
import sys
import threading
import time
import urllib.request
import urllib.error

REPO = "/home/joe/LLM-Setup"
OFEB = os.path.join(REPO, "tools/campaign/ofeb100")
STATE = "/home/joe/.local/state/ofeb100/qualification-corrected-1215"
GUARD_DIR = "/home/joe/engines/llmsetup-main/tools/qwenguard"
FROZEN = os.path.join(OFEB, "FROZEN-SUBSET.json")

LANES = {
    "gpu0": {
        "id": "gpu0", "label": "GPU0 Basalt", "model": "qwen4-35b-a3b",
        "upstream_host": "127.0.0.1", "upstream_port": 19297,
        "guard_port": 19197, "proxy_port": 19397,
    },
    "gpu1": {
        "id": "gpu1", "label": "GPU1 llama.cpp", "model": "gsq-iq3s-candidate",
        "upstream_host": "127.0.0.1", "upstream_port": 18999,
        "guard_port": 19198, "proxy_port": 19398,
    },
}

PROMPT_REPLACEMENTS = {
    "q07": [("an 8192-token completion budget", "a protocol-allocated completion budget")],
    "q09": [("Budget 8192 tokens,", "Budget: protocol-allocated completion tokens,")],
    "q11": [("an 8192-token budget", "a protocol-allocated completion budget")],
    "q12": [("Budget 8192 tokens,", "Budget: protocol-allocated completion tokens,")],
    "q16": [("Risk-critical, 8192 tokens,", "Risk-critical, protocol-allocated completion tokens,")],
    "q18": [("Budget 8192 tokens,", "Budget: protocol-allocated completion tokens,")],
    "q19": [("The code budget is 8192 tokens", "The code budget is the protocol-allocated completion budget")],
}

POLICY = {
    "source": "verified 2026-12-06/07 QwenGuard context-aware policy",
    "allocator": os.path.join(GUARD_DIR, "alloc.py"),
    "guard": os.path.join(GUARD_DIR, "qwenguard.py"),
    "reserve_answer": 8192,
    "reserve_toolcall": 1024,
    "has_tools": False,
    "min_reasoning": 256,
    "max_reasoning": 24576,
    "max_completion": None,
    "client_max_tokens": None,
    "requested_reasoning": None,
    "min_answer": 512,
    "temperature": 0,
    "attempts_per_task": 1,
    "concurrency_per_lane": 3,
}


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def frozen_tasks():
    d = json.load(open(FROZEN))
    return [x["task"] for x in d["accepted"]]


def task_dir(tid):
    return os.path.join(OFEB, "tasks", tid)


def tree_hash(tid):
    """Deterministic hash of tracked/input files in a task dir; excludes runtime __pycache__."""
    root = task_dir(tid)
    entries = []
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for fn in sorted(files):
            if fn.endswith((".pyc", ".pyo")):
                continue
            p = os.path.join(base, fn)
            rel = os.path.relpath(p, root)
            entries.append([rel, sha256_bytes(open(p, "rb").read())])
    return hashlib.sha256(json.dumps(entries, separators=(",", ":")).encode()).hexdigest()


def snapshot_frozen():
    return {tid: {"tree_hash": tree_hash(tid),
                   "task_json_sha256": sha256_bytes(open(os.path.join(task_dir(tid), "task.json"), "rb").read())}
            for tid in frozen_tasks()}


def adapt_prompt(tid, prompt):
    replacements = []
    adapted = prompt
    for old, new in PROMPT_REPLACEMENTS.get(tid, []):
        count = adapted.count(old)
        if count != 1:
            raise RuntimeError(f"adaptation {tid}: expected 1 occurrence of {old!r}, got {count}")
        adapted = adapted.replace(old, new, 1)
        replacements.append({"old": old, "new": new, "count": count})
    if "8192" in adapted:
        raise RuntimeError(f"adaptation {tid}: literal 8192 remains")
    return adapted, replacements


def load_tasks():
    out = []
    for tid in frozen_tasks():
        tj = json.load(open(os.path.join(task_dir(tid), "task.json")))
        adapted, reps = adapt_prompt(tid, tj["prompt"])
        out.append({
            "task": tid,
            "original_prompt": tj["prompt"],
            "adapted_prompt": adapted,
            "original_prompt_sha256": sha256_text(tj["prompt"]),
            "adapted_prompt_sha256": sha256_text(adapted),
            "seed": int(tj.get("seed", 0)),
            "declared_max_tokens": tj.get("max_tokens"),
            "replacements": reps,
            "adapted": adapted != tj["prompt"],
        })
    return out


def http_json(method, url, payload=None, timeout=120):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def lane_ctx(lane):
    props = http_json("GET", f"http://{lane['upstream_host']}:{lane['upstream_port']}/props", timeout=30)
    g = props.get("default_generation_settings") or {}
    if isinstance(g.get("n_ctx"), int) and g["n_ctx"] > 0:
        return g["n_ctx"], props
    raise RuntimeError(f"no n_ctx in /props for {lane['id']}")


def import_guard_modules():
    if GUARD_DIR not in sys.path:
        sys.path.insert(0, GUARD_DIR)
    import qwenguard as q
    return q, q._alloc


def count_exact(q, lane, model, prompt):
    old = getattr(q, "UPSTREAM", None)
    q.UPSTREAM = f"http://{lane['upstream_host']}:{lane['upstream_port']}"
    try:
        n, why, method = q.count_prompt_tokens({"model": model,
                                                "messages": [{"role": "user", "content": prompt}]})
        if n is None:
            raise RuntimeError(f"count failed {lane['id']}: {why}")
        return n, method
    finally:
        q.UPSTREAM = old


def expected_allocation(ctx, prompt_tokens):
    q, alloc = import_guard_modules()
    res = alloc.allocate(
        ctx, prompt_tokens, requested_reasoning=None, has_tools=False,
        reserve_answer=8192, reserve_toolcall=1024, min_reasoning=256,
        max_reasoning=24576, max_completion=None, client_max_tokens=None, min_answer=512)
    if not res.get("ok"):
        raise RuntimeError(f"allocation refused: {res}")
    # qwenguard.py post-allocation context safety clamp (same expression as live guard).
    wire_max = res["max_tokens"]
    room = ctx - int(prompt_tokens * 1.05) - 512
    if isinstance(wire_max, int) and wire_max > room:
        wire_max = max(alloc.MIN_ANSWER, room)
    wire_reason = res["reasoning_budget"]
    return {
        "allocated": res,
        "wire_reasoning_budget_tokens": wire_reason,
        "wire_max_tokens": wire_max,
        "wire_answer_space": wire_max - wire_reason,
        "remaining": ctx - prompt_tokens,
        "post_clamp_applied": wire_max != res["max_tokens"],
    }


def cmd_prepare(args):
    os.makedirs(STATE, exist_ok=True)
    q, alloc = import_guard_modules()
    snap = snapshot_frozen()
    tasks = load_tasks()
    out = {"at": now_iso(), "frozen_snapshot": snap, "policy": POLICY,
           "prompt_adaptation": [], "lanes": {}}
    for t in tasks:
        out["prompt_adaptation"].append({
            "task": t["task"], "adapted": t["adapted"],
            "original_prompt_sha256": t["original_prompt_sha256"],
            "adapted_prompt_sha256": t["adapted_prompt_sha256"],
            "replacements": t["replacements"],
            "declared_max_tokens": t["declared_max_tokens"], "seed": t["seed"],
        })
    for lane in LANES.values():
        ctx, props = lane_ctx(lane)
        lane_out = {"label": lane["label"], "model": lane["model"], "ctx": ctx,
                    "upstream": f"http://{lane['upstream_host']}:{lane['upstream_port']}",
                    "guard_port": lane["guard_port"], "proxy_port": lane["proxy_port"],
                    "tasks": {}}
        for t in tasks:
            n, method = count_exact(q, lane, lane["model"], t["adapted_prompt"])
            alloc_info = expected_allocation(ctx, n)
            lane_out["tasks"][t["task"]] = {
                "exact_prompt_tokens": n, "count_method": method,
                "ctx": ctx, "remaining": alloc_info["remaining"],
                "allocated": alloc_info["allocated"],
                "wire_reasoning_budget_tokens": alloc_info["wire_reasoning_budget_tokens"],
                "wire_max_tokens": alloc_info["wire_max_tokens"],
                "wire_answer_space": alloc_info["wire_answer_space"],
                "post_clamp_applied": alloc_info["post_clamp_applied"],
                "adapted_prompt_sha256": t["adapted_prompt_sha256"],
            }
        out["lanes"][lane["id"]] = lane_out
    path = os.path.join(STATE, "prepare.json")
    json.dump(out, open(path, "w"), indent=1)
    for lid, lane_out in out["lanes"].items():
        vals = list(lane_out["tasks"].values())
        print(f"{lid} ctx={lane_out['ctx']} tasks={len(vals)} "
              f"prompt_tokens=[{min(v['exact_prompt_tokens'] for v in vals)}..{max(v['exact_prompt_tokens'] for v in vals)}] "
              f"reasoning={sorted(set(v['wire_reasoning_budget_tokens'] for v in vals))} "
              f"wire_max_tokens=[{min(v['wire_max_tokens'] for v in vals)}..{max(v['wire_max_tokens'] for v in vals)}] "
              f"answer_space=[{min(v['wire_answer_space'] for v in vals)}..{max(v['wire_answer_space'] for v in vals)}] "
              f"post_clamp={sorted(set(v['post_clamp_applied'] for v in vals))}")
    print("PREPARED", path)


# ---------- qualification-only QwenGuard process ----------
def guard_main(lane_id):
    lane = LANES[lane_id]
    sys.path.insert(0, GUARD_DIR)
    import qwenguard as q
    q.UPSTREAM = f"http://127.0.0.1:{lane['proxy_port']}"
    q.LISTEN_PORT = lane["guard_port"]
    q.METRICS = os.path.join(STATE, f"metrics-{lane_id}.jsonl")
    q.MAX_COMPLETION = None  # verified 2026-12-06/07 policy: no fixed completion ceiling
    q.MAX_REASONING = 24576
    q.RESERVE_ANSWER = 8192
    q.RESERVE_TOOLCALL = 1024
    print(f"QUAL GUARD {lane_id} :{q.LISTEN_PORT} -> {q.UPSTREAM} max_completion=None "
          f"max_reasoning={q.MAX_REASONING} reserve={q.RESERVE_ANSWER}", flush=True)
    with q.Server(("127.0.0.1", q.LISTEN_PORT), q.Handler) as srv:
        srv.serve_forever()


# ---------- temporary capture proxy ----------
class ProxyServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class ProxyHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *args):
        pass

    def _proxy(self):
        lane = self.server.lane
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        if self.command == "POST" and self.path.split("?")[0] == "/v1/chat/completions" and body:
            try:
                parsed = json.loads(body)
            except Exception:
                parsed = None
            rec = {
                "ts": time.time(), "lane": lane["id"], "path": self.path,
                "body_bytes": len(body), "body_sha256": sha256_bytes(body),
                "body": parsed,
            }
            with self.server.log_lock:
                with open(self.server.log_path, "a") as f:
                    f.write(json.dumps(rec) + "\n")
        hdrs = {k: v for k, v in self.headers.items()
                if k.lower() not in ("host", "content-length", "connection", "accept-encoding")}
        conn = http.client.HTTPConnection(lane["upstream_host"], lane["upstream_port"], timeout=7200)
        try:
            conn.request(self.command, self.path, body=body, headers=hdrs)
            r = conn.getresponse()
            data = r.read()
            self.send_response_only(r.status, r.reason)
            for k, v in r.getheaders():
                if k.lower() in ("transfer-encoding", "content-length", "connection", "content-encoding"):
                    continue
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as e:
            msg = json.dumps({"error": f"capture proxy upstream failure: {type(e).__name__}: {e}"}).encode()
            try:
                self.send_response_only(502, "Bad Gateway")
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(msg)))
                self.end_headers()
                self.wfile.write(msg)
            except Exception:
                pass
        finally:
            conn.close()

    do_GET = _proxy
    do_POST = _proxy


def start_proxy(lane):
    log_path = os.path.join(STATE, f"wire-{lane['id']}.jsonl")
    open(log_path, "w").close()
    srv = ProxyServer(("127.0.0.1", lane["proxy_port"]), ProxyHandler)
    srv.lane = lane
    srv.log_path = log_path
    srv.log_lock = threading.Lock()
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    return srv


def wait_port(port, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            s = socket.create_connection(("127.0.0.1", port), timeout=1)
            s.close()
            return True
        except OSError:
            time.sleep(0.2)
    return False


def start_guard(lane):
    env = {k: v for k, v in os.environ.items() if not k.startswith("QG_")}
    cmd = [sys.executable, os.path.abspath(__file__), "--guard-lane", lane["id"]]
    log = open(os.path.join(STATE, f"guard-{lane['id']}.log"), "w")
    p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env, text=True)
    if not wait_port(lane["guard_port"], 30):
        p.terminate()
        raise RuntimeError(f"guard {lane['id']} did not listen on {lane['guard_port']}")
    return p


def stop_processes(guards, proxies):
    for p in guards:
        if p.poll() is None:
            p.terminate()
    for p in guards:
        try:
            p.wait(timeout=10)
        except Exception:
            p.kill()
    for s in proxies:
        try:
            s.shutdown()
            s.server_close()
        except Exception:
            pass


def guard_post(lane, prompt, seed, timeout=7200):
    body = {"model": lane["model"], "temperature": 0, "seed": seed,
            "messages": [{"role": "user", "content": prompt}]}
    data = json.dumps(body).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{lane['guard_port']}/v1/chat/completions",
                                 data=data,
                                 headers={"Content-Type": "application/json"}, method="POST")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            headers = dict(r.headers.items())
            return {"ok": True, "status": r.status, "headers": headers, "raw": raw,
                    "json": json.loads(raw), "seconds": round(time.time() - t0, 3)}
    except urllib.error.HTTPError as e:
        raw = e.read()
        return {"ok": False, "status": e.code, "headers": dict(e.headers.items()),
                "raw": raw, "json": None, "error": raw.decode(errors="replace")[:500],
                "seconds": round(time.time() - t0, 3)}
    except Exception as e:
        return {"ok": False, "status": None, "headers": {}, "raw": None,
                "json": None, "error": f"{type(e).__name__}: {e}",
                "seconds": round(time.time() - t0, 3)}


def read_jsonl(path):
    out = []
    if os.path.exists(path):
        for line in open(path):
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except Exception:
                    pass
    return out


def cmd_preflight(args):
    os.makedirs(STATE, exist_ok=True)
    snap_before = snapshot_frozen()
    proxies, guards = [], []
    try:
        for lane in LANES.values():
            proxies.append(start_proxy(lane))
        for lane in LANES.values():
            guards.append(start_guard(lane))
        # tiny probe through each qualification guard; same request path and policy as the run
        res = {"at": now_iso(), "note": "preflight wire verification probe; not one of the 26 tasks",
               "lanes": {}}
        for lane in LANES.values():
            prompt = "Reply READY only."
            out = guard_post(lane, prompt, 0, timeout=900)
            time.sleep(0.5)
            wire = read_jsonl(os.path.join(STATE, f"wire-{lane['id']}.jsonl"))
            metrics = read_jsonl(os.path.join(STATE, f"metrics-{lane['id']}.jsonl"))
            entry = {
                "model": lane["model"], "guard_port": lane["guard_port"],
                "proxy_port": lane["proxy_port"], "upstream_port": lane["upstream_port"],
                "response_ok": out.get("ok"), "status": out.get("status"),
                "seconds": out.get("seconds"), "error": out.get("error"),
                "response_keys": sorted((out.get("json") or {}).keys()),
                "usage": (out.get("json") or {}).get("usage"),
                "finish_reason": (((out.get("json") or {}).get("choices") or [{}])[0]).get("finish_reason"),
                "message_keys": sorted(((((out.get("json") or {}).get("choices") or [{}])[0]).get("message") or {}).keys()),
                "X-QG-Incomplete": out.get("headers", {}).get("X-QG-Incomplete"),
                "wire_records": len(wire),
                "wire_last": wire[-1] if wire else None,
                "metrics_records": len(metrics),
                "metrics_last": metrics[-1] if metrics else None,
            }
            res["lanes"][lane["id"]] = entry
            w = entry["wire_last"]["body"] if entry["wire_last"] else {}
            print(f"PREFLIGHT {lane['id']} ok={entry['response_ok']} finish={entry['finish_reason']} "
                  f"wire_max_tokens={w.get('max_tokens')} wire_reasoning={w.get('reasoning_budget_tokens')} "
                  f"prompt_tokens={entry['metrics_last'].get('prompt_tokens') if entry['metrics_last'] else None} "
                  f"incomplete_header={entry['X-QG-Incomplete']}")
        res["frozen_unchanged"] = snapshot_frozen() == snap_before
        path = os.path.join(STATE, "preflight.json")
        json.dump(res, open(path, "w"), indent=1)
        print("PREFLIGHT", path)
    finally:
        stop_processes(guards, proxies)


def score(task, text):
    tj = json.load(open(os.path.join(task_dir(task), "task.json")))
    check = tj["check"]
    work = os.path.join(STATE, "work", task)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work, exist_ok=True)
    name = check.get("write", {}).get("path", "model_output.txt")
    open(os.path.join(work, name), "w").write(text)
    argv = check["cmd"].split()
    if argv and argv[-1] == ".":
        argv[-1] = work
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    p = subprocess.run(argv, cwd=REPO, capture_output=True, text=True,
                       timeout=check.get("timeout", 300), env=env)
    payload = None
    for line in reversed(p.stdout.strip().splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                payload = json.loads(line)
                break
            except Exception:
                continue
    if payload is None:
        return {"verdict": "execution", "planned": None, "failed": None,
                "detail": (p.stderr or p.stdout)[-240:]}
    failed = len(payload.get("failed") or [])
    return {"verdict": "pass" if failed == 0 else "mismatch",
            "planned": payload.get("planned"), "failed": failed,
            "detail": (payload.get("failed") or [])[:3]}


def extract_usage(resp_json, headers=None):
    out = {"finish_reason": None, "completion_tokens": None, "reasoning_tokens": None,
           "answer_tokens": None, "reasoning_chars": None, "answer_chars": None,
           "prompt_tokens_reported": None, "content_text": "", "reasoning_text": ""}
    if not isinstance(resp_json, dict):
        return out
    ch = (resp_json.get("choices") or [{}])[0]
    out["finish_reason"] = ch.get("finish_reason")
    msg = ch.get("message") or {}
    content = msg.get("content") or ""
    reasoning = msg.get("reasoning_content") or msg.get("reasoning") or ""
    if not isinstance(content, str):
        content = json.dumps(content)
    if not isinstance(reasoning, str):
        reasoning = json.dumps(reasoning)
    out["content_text"] = content
    out["reasoning_text"] = reasoning
    out["answer_chars"] = len(content)
    out["reasoning_chars"] = len(reasoning)
    usage = resp_json.get("usage") or {}
    out["prompt_tokens_reported"] = usage.get("prompt_tokens")
    out["completion_tokens"] = usage.get("completion_tokens")
    for key in ("reasoning_tokens", "thinking_tokens"):
        if isinstance(usage.get(key), int):
            out["reasoning_tokens"] = usage[key]
    details = usage.get("completion_tokens_details") or {}
    if out["reasoning_tokens"] is None and isinstance(details.get("reasoning_tokens"), int):
        out["reasoning_tokens"] = details["reasoning_tokens"]
    if out["reasoning_tokens"] is not None and isinstance(out["completion_tokens"], int):
        out["answer_tokens"] = out["completion_tokens"] - out["reasoning_tokens"]
    return out


def tokenize_text(lane, text):
    """Tokenizer count via the lane's own /tokenize; a derived measure, not generation usage."""
    if not text:
        return 0
    try:
        out = http_json("POST", f"http://{lane['upstream_host']}:{lane['upstream_port']}/tokenize",
                        {"content": text}, timeout=120)
        toks = out.get("tokens") if isinstance(out, dict) else None
        return len(toks) if isinstance(toks, list) else None
    except Exception:
        return None


def run_one(lane, t, timeout):
    r = guard_post(lane, t["adapted_prompt"], t["seed"], timeout=timeout)
    started = time.time() - r["seconds"]
    rec = {"task": t["task"], "model": lane["model"], "seed": t["seed"],
           "adapted_prompt_sha256": t["adapted_prompt_sha256"],
           "ok": r["ok"], "status": r["status"], "error": r.get("error"),
           "guard_seconds": r["seconds"], "started_epoch": started}
    if not r["ok"] or not isinstance(r.get("json"), dict):
        rec.update({"verdict": "execution", "incomplete": True,
                    "incomplete_reason": "request_failed", "detail": r.get("error"),
                    "finish_reason": None, "completion_tokens": None,
                    "reasoning_tokens": None, "answer_tokens": None,
                    "reasoning_chars": None, "answer_chars": None})
        print(f"{lane['id']} {t['task']} EXEC {r.get('error')}", flush=True)
        return rec
    resp = r["json"]
    usage = extract_usage(resp, r.get("headers"))
    msg = ((resp.get("choices") or [{}])[0].get("message") or {})
    text = msg.get("content") or ""
    rec.update(usage)
    rec["prompt_tokens_reported"] = usage["prompt_tokens_reported"]
    rec["headers_incomplete"] = r.get("headers", {}).get("X-QG-Incomplete")
    rec["text_sha256"] = sha256_text(text)
    rec["text_chars"] = len(text)
    reasoning_text = usage.pop("reasoning_text", "") or ""
    rec["reasoning_text_sha256"] = sha256_text(reasoning_text)
    rec.pop("content_text", None)
    if isinstance(rec.get("reasoning_tokens"), int) is False:
        # Separate reasoning/answer token counts are not exposed in usage; derive them with
        # the lane's own tokenizer, recorded explicitly as derived, never as usage tokens.
        rec["reasoning_tokens_tokenized"] = tokenize_text(lane, reasoning_text)
        rec["answer_tokens_tokenized"] = tokenize_text(lane, text)
    else:
        rec["reasoning_tokens_tokenized"] = rec["reasoning_tokens"]
        rec["answer_tokens_tokenized"] = rec["answer_tokens"]
    rec["server_request_id"] = resp.get("id")
    rec["usage_raw"] = resp.get("usage")
    rec["timings_raw"] = resp.get("timings")
    rec["artifact"] = "```python" not in text
    rec["incomplete"] = (usage["finish_reason"] in ("length", "content_filter")
                         or not text.strip()
                         or (str(rec.get("headers_incomplete")) not in ("false", "None")))
    if rec["artifact"]:
        rec.update({"verdict": "artifact", "planned": None, "failed": None,
                    "detail": "no fenced python block"})
    else:
        rec.update(score(t["task"], text))
    rec["incomplete_reason"] = rec.get("headers_incomplete") if rec["incomplete"] else None
    print(f"{lane['id']} {t['task']} {rec['verdict']} finish={usage['finish_reason']} "
          f"comp={usage['completion_tokens']} sec={r['seconds']}", flush=True)
    return rec


def aggregate(records, wall_seconds):
    passed = [r for r in records if r["verdict"] == "pass"]
    comp_vals = [r["completion_tokens"] for r in records if isinstance(r.get("completion_tokens"), int)]
    all_comp = len(comp_vals) == len(records)
    total_comp = sum(comp_vals) if all_comp else None
    reason_vals = [r["reasoning_tokens"] for r in records if isinstance(r.get("reasoning_tokens"), int)]
    answer_vals = [r["answer_tokens"] for r in records if isinstance(r.get("answer_tokens"), int)]
    all_reason = len(reason_vals) == len(records)
    all_answer = len(answer_vals) == len(records)
    rtok_vals = [r["reasoning_tokens_tokenized"] for r in records if isinstance(r.get("reasoning_tokens_tokenized"), int)]
    atok_vals = [r["answer_tokens_tokenized"] for r in records if isinstance(r.get("answer_tokens_tokenized"), int)]
    all_rtok = len(rtok_vals) == len(records)
    all_atok = len(atok_vals) == len(records)
    n = len(records)
    return {
        "tasks": n,
        "accepted": len(passed),
        "accepted_rate": len(passed) / n if n else None,
        "mismatch_or_reject": sum(1 for r in records if r["verdict"] in ("mismatch", "reject")),
        "artifact": sum(1 for r in records if r["verdict"] == "artifact"),
        "execution_error": sum(1 for r in records if r["verdict"] == "execution"),
        "incomplete": sum(1 for r in records if r.get("incomplete")),
        "completion_tokens_total": total_comp,
        "reasoning_tokens_total_usage": sum(reason_vals) if all_reason else None,
        "answer_tokens_total_usage": sum(answer_vals) if all_answer else None,
        "reasoning_tokens_tokenized_total": sum(rtok_vals) if all_rtok else None,
        "answer_tokens_tokenized_total": sum(atok_vals) if all_atok else None,
        "reasoning_tokens_usage_available_all_tasks": all_reason,
        "answer_tokens_usage_available_all_tasks": all_answer,
        "separate_token_counts_note": "API usage reports total completion_tokens only; reasoning/answer split recorded as tokenized (lane /tokenize on separated texts), explicitly derived",
        "summed_task_seconds": round(sum(r.get("guard_seconds") or 0 for r in records), 3),
        "lane_wall_seconds": round(wall_seconds, 3),
        "tokens_per_accepted": (total_comp / len(passed)) if (all_comp and len(passed)) else None,
        "reasoning_tokens_tokenized_per_accepted": (sum(rtok_vals) / len(passed)) if (all_rtok and len(passed)) else None,
        "answer_tokens_tokenized_per_accepted": (sum(atok_vals) / len(passed)) if (all_atok and len(passed)) else None,
        "accepted_per_hour": (len(passed) * 3600.0 / wall_seconds) if wall_seconds > 0 else None,
    }


def lane_runtime(lane):
    ctx, props = lane_ctx(lane)
    models = http_json("GET", f"http://{lane['upstream_host']}:{lane['upstream_port']}/v1/models", timeout=30)
    g = props.get("default_generation_settings") or {}
    params = g.get("params") or {}
    return {
        "ctx": ctx,
        "model_alias": props.get("model_alias"),
        "build_info": props.get("build_info"),
        "default_max_tokens": params.get("max_tokens"),
        "default_n_predict": params.get("n_predict"),
        "chat_template_caps": props.get("chat_template_caps"),
        "models": models,
    }


def cmd_run(args):
    os.makedirs(STATE, exist_ok=True)
    prep_path = os.path.join(STATE, "prepare.json")
    if not os.path.exists(prep_path):
        raise SystemExit("run --prepare first")
    prep = json.load(open(prep_path))
    tasks = load_tasks()
    snap_before = snapshot_frozen()
    if snap_before != prep["frozen_snapshot"]:
        raise SystemExit("frozen task trees changed since prepare; refusing to run")
    adaptation_by_task = {x["task"]: x for x in prep["prompt_adaptation"]}
    for t in tasks:
        if sha256_text(t["adapted_prompt"]) != adaptation_by_task[t["task"]]["adapted_prompt_sha256"]:
            raise SystemExit(f"adapted prompt mismatch for {t['task']}")
    runtime_before = {lane["id"]: lane_runtime(lane) for lane in LANES.values()}
    concurrency = args.concurrency or POLICY["concurrency_per_lane"]
    timeout = args.timeout
    proxies, guards = [], []
    results = {"record": "ofeb100-qualification-corrected-1215",
               "at": now_iso(), "policy": POLICY,
               "frozen_subset": FROZEN, "frozen_snapshot": snap_before,
               "prompt_adaptation": prep["prompt_adaptation"],
               "prepare_request_sha256": sha256_bytes(open(prep_path, "rb").read()),
               "mode": "single-shot corrected-budget comparison",
               "rule": "one answer per task per configuration; no feedback, no retry, no tools; historical results unchanged",
               "runtime_before": runtime_before,
               "lanes": {}}
    try:
        for lane in LANES.values():
            proxies.append(start_proxy(lane))
        for lane in LANES.values():
            guards.append(start_guard(lane))
        # warm / verify readiness via guard GET models
        for lane in LANES.values():
            for _ in range(50):
                try:
                    http_json("GET", f"http://127.0.0.1:{lane['guard_port']}/v1/models", timeout=5)
                    break
                except Exception:
                    time.sleep(0.2)
        start_wall = time.time()
        lane_results = {}
        errors = []

        def run_lane(lane):
            t0 = time.time()
            recs = []
            with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as ex:
                futs = {ex.submit(run_one, lane, t, timeout): t for t in tasks}
                for fut in concurrent.futures.as_completed(futs):
                    try:
                        recs.append(fut.result())
                    except Exception as e:
                        t = futs[fut]
                        errors.append((lane["id"], t["task"], str(e)))
                        recs.append({"task": t["task"], "model": lane["model"], "verdict": "execution",
                                     "error": f"driver exception: {e}", "incomplete": True,
                                     "completion_tokens": None, "reasoning_tokens": None,
                                     "answer_tokens": None, "guard_seconds": None,
                                     "adapted_prompt_sha256": t["adapted_prompt_sha256"]})
            recs.sort(key=lambda r: [x["task"] for x in tasks].index(r["task"]))
            wall = time.time() - t0
            return lane["id"], recs, wall

        threads = {}
        for lane in LANES.values():
            th = threading.Thread(target=lambda ln=lane: lane_results.setdefault(ln["id"], run_lane(ln)))
            th.start()
            threads[lane["id"]] = th
        for th in threads.values():
            th.join()
        overall_wall = time.time() - start_wall
        # map wire records by adapted prompt hash
        all_wire_ok = True
        for lane in LANES.values():
            lid, recs, lane_wall = lane_results[lane["id"]]
            prep_lane = prep["lanes"][lid]
            lane_wire_ok = True
            wire = read_jsonl(os.path.join(STATE, f"wire-{lid}.jsonl"))
            wire_by_hash = {}
            for w in wire:
                b = w.get("body") or {}
                msgs = b.get("messages") or []
                if len(msgs) == 1 and isinstance(msgs[0], dict):
                    ph = sha256_text(msgs[0].get("content") or "")
                    wire_by_hash.setdefault(ph, []).append(b)
            for r in recs:
                ph = r["adapted_prompt_sha256"]
                bodies = wire_by_hash.get(ph, [])
                pre = prep_lane["tasks"][r["task"]]
                if len(bodies) != 1:
                    lane_wire_ok = False
                    r["wire_verification"] = {"ok": False, "matches": len(bodies)}
                    continue
                b = bodies[0]
                ok = (b.get("model") == lane["model"]
                      and b.get("temperature") == 0
                      and b.get("seed") == r["seed"]
                      and b.get("reasoning_budget_tokens") == pre["wire_reasoning_budget_tokens"]
                      and b.get("max_tokens") == pre["wire_max_tokens"])
                if not ok:
                    lane_wire_ok = False
                r["wire_verification"] = {
                    "ok": ok,
                    "reasoning_budget_tokens": b.get("reasoning_budget_tokens"),
                    "max_tokens": b.get("max_tokens"),
                    "model": b.get("model"), "temperature": b.get("temperature"),
                    "seed": b.get("seed"), "body_sha256": sha256_bytes(json.dumps(b).encode()),
                    "body_bytes": len(json.dumps(b).encode()),
                    "expected_reasoning_budget_tokens": pre["wire_reasoning_budget_tokens"],
                    "expected_max_tokens": pre["wire_max_tokens"],
                    "expected_prompt_tokens": pre["exact_prompt_tokens"],
                    "reported_prompt_tokens": r.get("prompt_tokens_reported"),
                    "prompt_token_delta": ((r.get("prompt_tokens_reported") - pre["exact_prompt_tokens"])
                                           if isinstance(r.get("prompt_tokens_reported"), int) else None),
                }
            if len(wire) != len(tasks):
                lane_wire_ok = False
            if not lane_wire_ok:
                all_wire_ok = False
            tasks_out = {}
            for r in recs:
                tid = r["task"]
                pre = prep_lane["tasks"][tid]
                adapt = adaptation_by_task[tid]
                body = {k: v for k, v in r.items() if k not in ("task", "adapted_prompt_sha256")}
                body["allocation"] = {
                    "exact_prompt_tokens": pre["exact_prompt_tokens"],
                    "count_method": pre["count_method"],
                    "ctx": pre["ctx"], "remaining": pre["remaining"],
                    "allocated_preclamp": pre["allocated"],
                    "wire_reasoning_budget_tokens": pre["wire_reasoning_budget_tokens"],
                    "wire_max_tokens": pre["wire_max_tokens"],
                    "wire_answer_space": pre["wire_answer_space"],
                    "post_clamp_applied": pre["post_clamp_applied"],
                }
                body["original_prompt_sha256"] = adapt["original_prompt_sha256"]
                body["adapted_prompt_sha256"] = adapt["adapted_prompt_sha256"]
                body["adapted_prompt"] = adapt["adapted"]
                tasks_out[tid] = body
            lane_block = {
                "model": lane["model"], "lane": lane["id"],
                "endpoint": f"qualification-only QwenGuard :{lane['guard_port']} -> capture proxy :{lane['proxy_port']} -> lane :{lane['upstream_port']}",
                "ctx": prep_lane["ctx"], "runtime": runtime_before[lid],
                "aggregate": aggregate(recs, lane_wall),
                "wire_records": len(wire), "wire_all_matched": lane_wire_ok,
                "tasks": tasks_out,
            }
            results["lanes"][lid] = lane_block
            print("LANE DONE", lid, json.dumps(lane_block["aggregate"]), flush=True)
        results["overall_wall_seconds"] = round(overall_wall, 3)
        results["driver_errors"] = errors
        results["wire_verification_all_ok"] = all_wire_ok
        results["frozen_unchanged"] = snapshot_frozen() == snap_before
        results["historical_results"] = "QUALIFICATION.json preserved unchanged; this block is separate"
        out_path = args.out or os.path.join(OFEB, "QUALIFICATION-CORRECTED-1215.json")
        json.dump(results, open(out_path, "w"), indent=1)
        print("RESULTS", out_path, "wall", round(overall_wall, 1), "wire_ok", all_wire_ok,
              "frozen_unchanged", results["frozen_unchanged"], flush=True)
    finally:
        stop_processes(guards, proxies)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--guard-lane", choices=list(LANES))
    ap.add_argument("--prepare", action="store_true")
    ap.add_argument("--preflight", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--concurrency", type=int, default=0)
    ap.add_argument("--timeout", type=int, default=7200)
    a = ap.parse_args()
    if a.guard_lane:
        guard_main(a.guard_lane); return
    if a.prepare:
        cmd_prepare(a); return
    if a.preflight:
        cmd_preflight(a); return
    if a.run:
        cmd_run(a); return
    ap.print_help()


if __name__ == "__main__":
    main()
