#!/usr/bin/env python3
"""h1 with the verification instruction at a matched, adequate budget.

The earlier arm truncated because the instruction lengthens reasoning past the
frozen 8000 cap. Here both arms get 16000 so the ONLY difference is the system
message.
"""
import json, re, sys, time, urllib.request

SUITE = "/home/joe/LLM-suite/placeholder"
SUITE = "/home/joe/LLM-Setup/results/candidates-2026-12-07-gsq-iq3s/configs/suite_v2.json"
SYS = ("You are a careful software engineer. Before you answer, re-read the specification and "
       "check your implementation against EVERY clause, including any clause about edge cases, "
       "touching/adjacent values, ordering, defaults and error conditions. Correct any clause you "
       "have missed. Then output only the single fenced python block requested.")

def norm(o):
    if isinstance(o,(list,tuple)): return ("l", tuple(norm(v) for v in o))
    if isinstance(o,dict): return ("d", tuple(sorted((k,norm(v)) for k,v in o.items())))
    return ("v", o)

def grade(case, content):
    b = re.findall(r"```(?:python|py)?\s*\n(.*?)```", content, re.S)
    if not b: return 0, len(case["tests"]), "no block"
    ns = {}
    try: exec(compile(b[-1], "<m>", "exec"), ns)
    except Exception as e: return 0, len(case["tests"]), f"{type(e).__name__}"
    fn = ns.get(case["fn"])
    if not callable(fn): return 0, len(case["tests"]), "no fn"
    p=0; err=None
    for args, exp in case["tests"]:
        try: got = fn(*args)
        except Exception as e:
            if exp == "ERR": p += 1
            else: err = err or f"raised {type(e).__name__}"
            continue
        if exp == "ERR": err = err or "expected ValueError"; continue
        if norm(got) == norm(exp): p += 1
        else: err = err or f"got {got!r}"[:70]
    return p, len(case["tests"]), err

port=int(sys.argv[1]); model=sys.argv[2]; label=sys.argv[3]; out=sys.argv[4]
reps=int(sys.argv[5]); budget=int(sys.argv[6])
suite=json.load(open(SUITE))
case=[c for c in suite["code_hard"] if c["id"]=="h1_ledger_parse"][0]
for use_sys in (False,True):
    arm="verify" if use_sys else "plain"; okc=0; tr=0
    for rep in range(reps):
        msgs=([{"role":"system","content":SYS}] if use_sys else [])+[{"role":"user","content":case["prompt"]}]
        body={"model":model,"messages":msgs,"temperature":1.0,"top_p":0.95,"top_k":20,"min_p":0.0,
              "max_tokens":budget,"reasoning_effort":"xhigh",
              "chat_template_kwargs":{"preserve_thinking":True},"stream":False,"cache_prompt":False}
        req=urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
            data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
        t0=time.monotonic()
        try:
            with urllib.request.urlopen(req,timeout=1800) as r: dd=json.load(r)
            ch=dd["choices"][0]; content=(ch.get("message") or {}).get("content") or ""
            u=dd.get("usage") or {}; ct=u.get("completion_tokens"); fin=ch.get("finish_reason")
            p,n,err=grade(case,content); ok=(p==n)
        except Exception as e:
            content="";ct=None;fin="ERROR";p=0;n=len(case["tests"]);err=type(e).__name__;ok=False
        if ok: okc+=1
        if fin=="length": tr+=1
        open(out,"a").write(json.dumps({"label":label,"arm":arm,"case":"h1_ledger_parse","rep":rep,
            "ok":ok,"passed":p,"n":n,"grade_error":err,"completion_tokens":ct,"finish":fin,
            "budget":budget,"wall_s":round(time.monotonic()-t0,1)})+"\n")
    print(f"{label} h1 {arm:6} budget={budget} {okc}/{reps} truncations={tr}", flush=True)
