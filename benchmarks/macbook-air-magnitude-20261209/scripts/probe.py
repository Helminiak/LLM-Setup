import json, sys, urllib.request

model = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
for i in range(n):
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": "Write one short sentence about the sea."}], "max_tokens": 64, "temperature": 0, "reasoning_effort": "none"}).encode()
    req = urllib.request.Request("http://127.0.0.1:10100/inference/v1/chat/completions", data=body, headers={"Content-Type": "application/json"})
    d = json.loads(urllib.request.urlopen(req, timeout=900).read())
    t = d.get("timings", {})
    print(json.dumps({"i": i, "pred": t.get("predicted_per_second"), "pp": t.get("prompt_per_second"), "ct": d["usage"]["completion_tokens"]}))
