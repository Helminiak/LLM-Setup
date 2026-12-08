#!/usr/bin/env python3
"""Does an explicit verification protocol reduce false completions?

Same task, same prompt, same sampling. The ONLY difference is an added system
message instructing clause-by-clause verification before answering. Failures are
counted in the denominator; nothing is dropped.
"""
import json, re, sys, time, urllib.request, hashlib

SUITE = "/home/joe/LLM-Setup/results/candidates-2026-12-07-gsq-iq3s/configs/suite_v2.json"
SYS = ("You are a careful software engineer. Before you answer, re-read the specification and "
       "check your implementation against EVERY clause, including any clause about edge cases, "
       "touching/adjacent values, ordering, defaults and error conditions. Correct any clause you "
       "have missed. Then output only the single fenced python block requested.")

def norm(o):
    if isinstance(o,(list,tuple)): return ("l", tuple(norm(v) for v in o))
    if isinstance(o,dict): return ("d", tuple(sorted((k,norm(v)) for k,v in o.items())))
    return ("v", o)

def extract(text):
    b = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    return b[-1] if b else None

def grade(case, content):
    code = extract(content)
    if code is None: return 0, len(case["tests"]), "no block"
    ns = {}
    try: exec(compile(code, "<m>", "exec"), ns)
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
        else: err = err or f"got {got!r}"[:80]
    return p, len(case["tests"]), err

def ask(port, model, case, use_sys, budget):
    msgs = ([{"role":"system","content":SYS}] if use_sys else []) + \
           [{"role":"user","content":case["prompt"]}]
    body = {"model":model,"messages":msgs,"temperature":1.0,"top_p":0.95,"top_k":20,"min_p":0.0,
            "max_tokens":budget,"reasoning_effort":"xhigh",
            "chat_template_kwargs":{"preserve_thinking":True},"stream":False,"cache_prompt":False}
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
        data=json.dumps(body).encode(), headers={"Content-Type":"application/json"})
    t0=time.monotonic()
    with urllib.request.urlopen(req, timeout=1800) as r: d=json.load(r)
    ch=d["choices"][0]; m=ch.get("message") or {}; u=d.get("usage") or {}
    return (m.get("content") or ""), u.get("completion_tokens"), ch.get("finish_reason"), time.monotonic()-t0

def main():
    port=int(sys.argv[1]); model=sys.argv[2]; label=sys.argv[3]; out=sys.argv[4]
    reps=int(sys.argv[5]) if len(sys.argv)>5 else 20
    suite=json.load(open(SUITE))
    cases={c["id"]:c for cat in suite for c in suite[cat] if isinstance(suite[cat],list) and "id" in c and "tests" in c}
    targets=[("c4_merge_intervals",8000),("h1_ledger_parse",8000)]
    for use_sys in (False,True):
        for cid,budget in targets:
            case=cases[cid]; arm="verify" if use_sys else "plain"
            okc=0
            for rep in range(reps):
                try:
                    content,ct,fin,wall=ask(port,model,case,use_sys,budget)
                    p,n,err=grade(case,content)
                    ok=(p==n)
                except Exception as e:
                    p,n,err,ct,fin,wall=0,len(case["tests"]),f"{type(e).__name__}",None,"ERROR",0
                    ok=False
                if ok: okc+=1
                rec={"label":label,"arm":arm,"case":cid,"rep":rep,"ok":ok,"passed":p,"n":n,
                     "grade_error":err,"completion_tokens":ct,"finish":fin,
                     "wall_s":round(wall,1),"ts":round(time.time(),1)}
                open(out,"a").write(json.dumps(rec)+"\n")
            print(f"{label} {cid:20} {arm:6} {okc}/{reps}", flush=True)

if __name__ == "__main__":
    main()
