import json,urllib.request,threading,time,subprocess
EP="http://127.0.0.1:18998"  # HISTORICAL fixture: port was 18998 at test time, lane is now 18996
d=json.load(open("/tmp/doc.json"));doc=d["doc"]
peak=0;stop=False
def samp():
    global peak
    while not stop:
        try:
            v=int(subprocess.run(["nvidia-smi","--id=1","--query-gpu=memory.used","--format=csv,noheader,nounits"],capture_output=True,text=True,timeout=5).stdout.strip())
            peak=max(peak,v)
        except Exception: pass
        time.sleep(1)
threading.Thread(target=samp,daemon=True).start()
body={"model":"qwen4-abliterated","max_tokens":64,"temperature":0,
 "messages":[{"role":"user","content":doc+"\n\nQuestion: what is the vault code? Answer with the code only."}]}
t0=time.time()
r=urllib.request.Request(EP+"/v1/chat/completions",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
resp=json.loads(urllib.request.urlopen(r,timeout=1800).read())
stop=True
t=resp["timings"];m=resp["choices"][0]["message"]
print(json.dumps({"wall_s":round(time.time()-t0,1),"prompt_tokens":resp["usage"]["prompt_tokens"],
 "doc_tokens":d["doc_tokens"],"prefill_tps":round(t["prompt_per_second"],1),
 "decode_tps":round(t["predicted_per_second"],1),"finish":resp["choices"][0]["finish_reason"],
 "answer":(m.get("content") or "")[:80],"needle_ok":"7481-QX" in ((m.get("content") or "")+(m.get("reasoning_content") or "")),
 "peak_vram_mib":peak,"draft":t["draft_n"],"acc":t["draft_n_accepted"]},indent=1))
