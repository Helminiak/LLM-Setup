#!/usr/bin/env python3
import argparse, json, os, re, subprocess, sys, tempfile, time, urllib.request, statistics
REASONING = ""
def post(base, model, msgs, max_tokens=256, stream=False, temperature=0.0):
    body = {"model": model, "messages": msgs, "max_tokens": max_tokens, "temperature": temperature, "stream": stream}
    if REASONING: body["reasoning_effort"] = REASONING
    req = urllib.request.Request(base.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "Authorization": "Bearer local"})
    t0 = time.time()
    if not stream:
        with urllib.request.urlopen(req, timeout=1800) as r:
            d = json.loads(r.read())
        txt = d["choices"][0]["message"].get("content") or ""
        return {"text": txt, "usage": d.get("usage") or {}, "wall": time.time() - t0, "ttft": None}
    ttft = None
    parts = []
    usage = {}
    with urllib.request.urlopen(req, timeout=1800) as r:
        for raw in r:
            line = raw.decode().strip()
            if not line.startswith("data:"): continue
            payload = line[5:].strip()
            try:
                obj = json.loads(payload)
            except ValueError:
                continue
            if obj.get("usage"): usage = obj["usage"]
            for ch in obj.get("choices") or []:
                piece = (ch.get("delta") or {}).get("content")
                if piece:
                    if ttft is None: ttft = time.time() - t0
                    parts.append(piece)
    txt = "".join(parts)
    if not usage: usage = {"completion_tokens": max(1, len(txt) // 4)}
    return {"text": txt, "usage": usage, "wall": time.time() - t0, "ttft": ttft}
def mem():
    out = {}
    v = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
    for ln in v.splitlines()[1:]:
        k, _, val = ln.partition(":")
        out[k.strip()] = val.strip().rstrip(".")
    out["swap"] = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout.strip()
    return out
SEM = [
 ("capital_au", "What is the capital of Australia? Reply with the city name only.", ["canberra"]),
 ("arith", "Compute 17*23. Reply with the number only.", ["391"]),
 ("reverse", "Reverse the letters of the word stressed. Reply with only the reversed word.", ["desserts"]),
 ("symbol", "What is the chemical symbol for tungsten? Reply with the symbol only.", ["w"]),
 ("weight", "Which is heavier: 1 kg of feathers or 1 kg of steel? Reply equal, feathers or steel.", ["equal", "same"]),
]
CODE_PROMPT = "Write a Python function merge(intervals) that merges overlapping closed integer intervals and returns them sorted. Output only a python code block."
TESTS = [
 "assert [list(x) for x in merge([[1,3],[2,6],[8,10],[15,18]])] == [[1,6],[8,10],[15,18]]",
 "assert [list(x) for x in merge([[1,4],[4,5]])] == [[1,5]]",
 "assert merge([]) == []",
]
def grade_code(text):
    m = re.search(r"```(?:python)?(.*?)```", text, re.S)
    code = m.group(1) if m else text
    ns = {}
    try:
        exec(code, ns)
        for t in TESTS: exec(t, ns)
        return True, "pass"
    except Exception as e:
        return False, repr(e)[:200]
FILLER = "Distributed systems trade consistency for availability under partition. " * 8
NEEDLE = "The deployment access code is ZX-4471-QP."
def ctx_prompt(target):
    reps = max(1, int(target * 0.75 / 90))
    body = FILLER * reps
    h = len(body) // 2
    body = body[:h] + " " + NEEDLE + " " + body[h:]
    return "Read the text and answer the question at the end." + chr(10) + body + chr(10) + "Question: What is the deployment access code? Reply with the code only."
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ctx", default="4096,8192,16384,32768")
    ap.add_argument("--pid", default="")
    ap.add_argument("--sustained", type=int, default=0)
    ap.add_argument("--maxout", type=int, default=256)
    ap.add_argument("--reasoning", default="")
    a = ap.parse_args()
    global REASONING
    REASONING = a.reasoning
    res = {"label": a.label, "base": a.base, "model": a.model, "started": time.time(), "mem_start": mem(), "sem": [], "code": None, "json": None, "tp": [], "ctx": [], "sustained": []}
    for cid, prompt, expects in SEM:
        r = post(a.base, a.model, [{"role": "user", "content": prompt}], 64)
        txt = r["text"].strip()
        low = txt.lower()
        ok = any(e in low for e in expects)
        if cid == "symbol": ok = bool(re.search(r"\bw\b", low))
        res["sem"].append({"id": cid, "ok": ok, "text": txt[:200], "wall": round(r["wall"], 2)})
    r = post(a.base, a.model, [{"role": "user", "content": CODE_PROMPT}], a.maxout)
    ok, why = grade_code(r["text"])
    res["code"] = {"ok": ok, "why": why, "wall": round(r["wall"], 2), "usage": r["usage"], "text": r["text"][:600]}
    jp = "Return only JSON with keys severity (low, medium or high), count (integer) and tags (array of strings) for this log: ERROR 3 retries exhausted, service db."
    r = post(a.base, a.model, [{"role": "user", "content": jp}], 128)
    try:
        obj = json.loads(re.search(r"\{.*\}", r["text"], re.S).group(0))
        jok = obj.get("severity") in ("low", "medium", "high") and isinstance(obj.get("count"), int) and isinstance(obj.get("tags"), list)
    except Exception as e:
        jok = False
        obj = repr(e)[:200]
    res["json"] = {"ok": jok, "obj": obj, "wall": round(r["wall"], 2)}
    tp_prompt = "Summarize the following in exactly one sentence." + chr(10) + FILLER * 12
    for i in range(3):
        r = post(a.base, a.model, [{"role": "user", "content": tp_prompt}], 256, stream=True)
        u = r["usage"]
        ct = u.get("completion_tokens") or max(1, len(r["text"]) // 4)
        pt = u.get("prompt_tokens")
        dec = ct / max(1e-6, r["wall"] - (r["ttft"] or 0))
        res["tp"].append({"rep": i, "wall": round(r["wall"], 2), "ttft": round(r["ttft"], 3) if r["ttft"] else None, "pt": pt, "ct": ct, "decode_tps": round(dec, 2)})
    for target in [int(x) for x in a.ctx.split(",") if x.strip()]:
        p = ctx_prompt(target)
        try:
            r = post(a.base, a.model, [{"role": "user", "content": p}], 32)
            res["ctx"].append({"target": target, "ok": "ZX-4471-QP" in r["text"].upper(), "pt": r["usage"].get("prompt_tokens"), "wall": round(r["wall"], 2), "text": r["text"][:80]})
        except Exception as e:
            res["ctx"].append({"target": target, "error": repr(e)[:200]})
        res["mem_after_ctx"] = mem()
    if a.sustained: sustained(a, res)
    res["mem_end"] = mem()
    res["ended"] = time.time()
    res["sem_pass"] = sum(1 for s in res["sem"] if s["ok"])
    with open(a.out, "w") as f: json.dump(res, f, indent=1)
    print(json.dumps({"label": res["label"], "sem_pass": res["sem_pass"], "code": res["code"] and res["code"]["ok"], "json_ok": res["json"]["ok"], "tp": res["tp"], "ctx": res["ctx"]}, indent=1)[:2500])
def rss(pid):
    if not pid: return None
    o = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return int(o) // 1024 if o else None
def sustained(a, res):
    t_end = time.time() + a.sustained
    n = 0
    while a.sustained and time.time() < t_end:
        r = post(a.base, a.model, [{"role": "user", "content": CODE_PROMPT}], 160, stream=True)
        m = mem()
        res["sustained"].append({"n": n, "wall": round(r["wall"], 2), "rss_mb": rss(a.pid), "free": m.get("Pages free"), "swap": m.get("swap")})
        n += 1
if __name__ == "__main__": main()
