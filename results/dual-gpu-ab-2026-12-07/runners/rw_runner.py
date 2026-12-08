#!/usr/bin/env python3
"""Real-world (Flow42 / NinjaScript domain) A/B runner over the frozen fixture.

Grading is executable and deterministic: the model's function is called with the
frozen arguments and the result compared to the frozen expectation. "ERR" means
the call must raise.
"""
import hashlib, json, re, sys, time, urllib.request, argparse

FIX = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/dualgpu/realworld/realworld_suite.json"

def norm(o):
    if isinstance(o,(list,tuple)): return ("l", tuple(norm(v) for v in o))
    if isinstance(o,dict): return ("d", tuple(sorted((k,norm(v)) for k,v in o.items())))
    if isinstance(o,float) and o.is_integer(): return ("v", float(o))
    return ("v", o)

def extract_code(text):
    b = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    return b[-1] if b else None

def grade(case, content):
    code = extract_code(content)
    if code is None: return 0, len(case["tests"]), "no fenced python block"
    ns = {}
    try: exec(compile(code, "<model>", "exec"), ns)
    except Exception as e: return 0, len(case["tests"]), f"{type(e).__name__}: {e}"
    fn = ns.get(case["fn"])
    if not callable(fn): return 0, len(case["tests"]), f"{case['fn']} not defined"
    p=0; err=None
    for args, exp in case["tests"]:
        try:
            got = fn(*args)
        except Exception as e:
            if exp == "ERR": p += 1
            else: err = err or f"raised {type(e).__name__}: {e}"
            continue
        if exp == "ERR":
            err = err or "expected ValueError, returned normally"; continue
        if norm(got) == norm(exp): p += 1
        else: err = err or f"got {got!r} want {exp!r}"
    return p, len(case["tests"]), err

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--port",type=int,required=True); ap.add_argument("--model",required=True)
    ap.add_argument("--label",required=True); ap.add_argument("--out",required=True)
    ap.add_argument("--rep",type=int,default=0); ap.add_argument("--budget",type=int,default=16384)
    ap.add_argument("--suite",default=FIX)
    a=ap.parse_args()
    suite=json.load(open(a.suite))
    rows=[]
    for case in suite:
        body={"model":a.model,"messages":[{"role":"user","content":case["prompt"]}],
              "temperature":1.0,"top_p":0.95,"top_k":20,"min_p":0.0,
              "max_tokens":a.budget,"reasoning_effort":"xhigh",
              "chat_template_kwargs":{"preserve_thinking":True},
              "stream":False,"cache_prompt":False}
        t0=time.monotonic()
        try:
            req=urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions",
                data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=1800) as r: dd=json.load(r)
        except Exception as e:
            row={"label":a.label,"rep":a.rep,"case":case["id"],"ok":False,"passed":0,
                 "n":len(case["tests"]),"grade_error":f"{type(e).__name__}: {e}"}
            rows.append(row); open(a.out,"a").write(json.dumps(row)+"\n"); continue
        wall=time.monotonic()-t0
        ch=dd["choices"][0]; m=ch.get("message") or {}; u=dd.get("usage") or {}
        au=dd.get("timings") or {}
        content=m.get("content") or ""
        if case.get("expect_exact") is not None:
            got = content.strip()
            ok = (got == case["expect_exact"].strip())
            p, n, err = int(ok), 1, (None if ok else f"echo mismatch len {len(got)} vs {len(case['expect_exact'])}")
        else:
            p,n,err=grade(case,content)
        row={"label":a.label,"rep":a.rep,"case":case["id"],"ok":(p==n),"passed":p,"n":n,
             "grade_error":err,"finish":ch.get("finish_reason"),
             "prompt_tokens":u.get("prompt_tokens"),"completion_tokens":u.get("completion_tokens"),
             "reasoning_chars":len(m.get("reasoning_content") or ""),"content_chars":len(content),
             "wall_s":round(wall,2),"decode_tps":au.get("predicted_per_second"),
             "prefill_tps":au.get("prompt_per_second"),"ttft_ms":au.get("prompt_ms"),
             "truncated":ch.get("finish_reason")=="length",
             "content_sha256":hashlib.sha256(content.encode()).hexdigest()[:16],"ts":round(time.time(),1)}
        rows.append(row); open(a.out,"a").write(json.dumps(row)+"\n")
        print(json.dumps({k:row[k] for k in ("case","ok","passed","n","completion_tokens","wall_s","decode_tps")}),flush=True)
    ok=sum(1 for r in rows if r["ok"])
    print(f"SUMMARY {a.label}: {ok}/{len(rows)} cases, assertions "
          f"{sum(r['passed'] for r in rows)}/{sum(r['n'] for r in rows)}, "
          f"tokens {sum(r.get('completion_tokens') or 0 for r in rows)}, "
          f"wall {sum(r.get('wall_s') or 0 for r in rows):.1f}s",flush=True)

if __name__=="__main__": main()
