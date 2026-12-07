"""Concurrent endurance qualification for both lanes, through their QwenGuard proxies.

Runs two worker threads (one per lane) issuing a rotating mix of workloads for a fixed duration,
plus a telemetry sampler. Every response is integrity-checked; nothing is scored as success merely
because the HTTP status was 200.

Records (JSONL, one per event):
  {"kind":"req", lane, workload, http, finish, prompt_tokens, completion_tokens, wall_s,
   decode_tps, ok, incomplete, incomplete_reason, escaped, content_chars, ts}
  {"kind":"telemetry", ts, gpu:[...], mem_used_gib, swap_used_gib, ...}
  {"kind":"identity", lane, alias, build, model_path, ts}
"""
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

DURATION = int(os.environ.get("ENDURANCE_SECONDS", str(4 * 3600)))
OUT = os.environ.get("ENDURANCE_OUT", "/home/joe/.local/state/qwenguard/endurance2.jsonl")
LANES = [
    {"name": "GPU0-IQ4XS-Q8engram", "port": 19097, "model": "qwen4-iq4xs-q8engram-gpu0-qualification",
     "ctx": 131072},
    {"name": "GPU1-IQ3S", "port": 19098, "model": "gsq-iq3s-candidate", "ctx": 262144},
]

_lock = threading.Lock()


def emit(rec):
    with _lock:
        with open(OUT, "a") as f:
            f.write(json.dumps(rec) + "\n")


def post(lane, payload, timeout=1800):
    req = urllib.request.Request(
        f"http://127.0.0.1:{lane['port']}/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
        wall = time.time() - t0
        d = json.loads(raw)
        ch = (d.get("choices") or [{}])[0]
        msg = ch.get("message") or {}
        content = msg.get("content") or ""
        u = d.get("usage") or {}
        ct = u.get("completion_tokens")
        return dict(_content=content, http=200, wall_s=round(wall, 2), finish=ch.get("finish_reason"),
                    prompt_tokens=u.get("prompt_tokens"), completion_tokens=ct,
                    content_chars=len(content), has_tool_calls=bool(msg.get("tool_calls")),
                    decode_tps=round(ct / wall, 1) if ct and wall else None)
    except urllib.error.HTTPError as e:
        return dict(http=e.code, wall_s=round(time.time() - t0, 2),
                    error=e.read()[:200].decode("utf-8", "replace"))
    except Exception as e:
        return dict(http=None, wall_s=round(time.time() - t0, 2), error=f"{type(e).__name__}: {e}")


# --- workload mix -----------------------------------------------------------
def wl_short(lane):
    return dict(messages=[{"role": "user", "content": "Reply with exactly one word: READY"}],
                max_tokens=2048, temperature=0.0)


def wl_code(lane):
    return dict(messages=[{"role": "user", "content":
                          "Write a Python function `def dedupe(items)` that removes duplicates while "
                          "preserving first-occurrence order. Return only the code."}],
                max_tokens=4096, temperature=0.2)


def wl_merge(lane):
    return dict(messages=[{"role": "user", "content":
                          "Given half-open ranges [(1,3),(3,5),(8,9)], merge overlapping and "
                          "touching ranges. Return only the resulting list."}],
                max_tokens=2048, temperature=0.0)


def wl_tools(lane):
    return dict(messages=[{"role": "user", "content": "What is 17 * 23? Reply with the number only."}],
                max_tokens=2048, temperature=0.0,
                tools=[{"type": "function", "function": {
                    "name": "calc", "description": "evaluate arithmetic",
                    "parameters": {"type": "object",
                                   "properties": {"expr": {"type": "string"}},
                                   "required": ["expr"]}}}])


NEEDLE = "QX-7741-KM"


def wl_long(lane):
    """Near-context-window retrieval: a needle buried in bulk text.

    The runner records whether the needle actually came back. Checking only that the response
    was non-empty would score a confidently wrong answer as a pass - the exact failure mode this
    whole exercise exists to detect. (The first 4-hour run did NOT check this; noted in the report.)
    """
    # ~4 characters per token; build half the budget, then use the body twice.
    target_tokens = int(lane["ctx"] * 0.70)
    target_chars = target_tokens * 4
    unit = "lorem ipsum dolor sit amet consectetur adipiscing elit "
    half = max(1, (target_chars // 2) // len(unit))
    body = unit * half
    msg = (f"{body}\n\nIMPORTANT: the access code is {NEEDLE}. Remember it.\n\n{body}"
           "\n\nWhat is the access code? Reply with it exactly.")
    return dict(messages=[{"role": "user", "content": msg}], max_tokens=4096, temperature=0.0)


WORKLOADS = [("short", wl_short), ("code", wl_code), ("merge", wl_merge), ("tools", wl_tools)]


def lane_worker(lane, deadline):
    i = 0
    while time.time() < deadline:
        i += 1
        # every 12th request is a long-context probe
        if i % 12 == 0:
            name, payload = "longctx", wl_long(lane)
        else:
            name, fn = WORKLOADS[i % len(WORKLOADS)]
            payload = fn(lane)
        payload["model"] = lane["model"]
        payload["stream"] = False
        r = post(lane, payload)
        if name == "longctx":
            r["needle_found"] = (NEEDLE in (r.pop("_content", "") or ""))
        # A pure tool-call turn legitimately carries no assistant text, so "no content"
        # only counts as a failure when there were no tool calls either.
        ok = (r.get("http") == 200 and r.get("finish") in ("stop", "tool_calls")
              and ((r.get("content_chars") or 0) > 0 or r.get("has_tool_calls")))
        # For the retrieval probe, non-empty output is not enough: the needle must be present.
        if ok and name == "longctx":
            ok = r.get("needle_found") is True
        emit(dict(kind="req", lane=lane["name"], workload=name, ok=ok, ts=time.time(), **r))
        time.sleep(1)


def telemetry(deadline):
    while time.time() < deadline:
        try:
            q = subprocess.run(
                ["nvidia-smi", "--query-gpu=index,memory.used,utilization.gpu,temperature.gpu,power.draw",
                 "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20).stdout
            gpus = [dict(zip(("index", "vram_mib", "util", "temp_c", "power_w"),
                             [x.strip() for x in line.split(",")]))
                    for line in q.strip().splitlines() if line.strip()]
            mi = {}
            for line in open("/proc/meminfo"):
                k, v = line.split(":", 1)
                mi[k] = int(v.split()[0])
            swap = 0
            try:
                for line in open("/proc/swaps").read().splitlines()[1:]:
                    swap += int(line.split()[2])
            except Exception:
                pass
            emit(dict(kind="telemetry", ts=time.time(),
                      gpu=gpus,
                      mem_avail_gib=round(mi.get("MemAvailable", 0) / 1048576, 2),
                      swap_used_gib=round(swap / 1048576, 2),
                      load1=round(os.getloadavg()[0], 2)))
        except Exception as e:
            emit(dict(kind="telemetry_error", ts=time.time(), error=str(e)))
        time.sleep(30)


def identity_once():
    for lane in LANES:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{lane['port']}/props", timeout=15) as r:
                d = json.load(r)
            emit(dict(kind="identity", lane=lane["name"], ts=time.time(),
                      alias=d.get("model_path"), build=d.get("build_info")))
        except Exception as e:
            emit(dict(kind="identity_error", lane=lane["name"], ts=time.time(), error=str(e)))


def main():
    deadline = time.time() + DURATION
    print(f"endurance: {DURATION}s, out={OUT}", flush=True)
    identity_once()
    threads = [threading.Thread(target=lane_worker, args=(ln, deadline), daemon=True) for ln in LANES]
    threads.append(threading.Thread(target=telemetry, args=(deadline,), daemon=True))
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    identity_once()
    print("endurance complete", flush=True)


if __name__ == "__main__":
    main()
