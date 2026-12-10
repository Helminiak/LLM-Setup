import json, sys, time
import bench

base, model = sys.argv[1], sys.argv[2]
ctxs = [int(x) for x in sys.argv[3].split(",")]
bench.REASONING = "none"
out = []
for t in ctxs:
    t0 = time.time()
    try:
        r = bench.post(base, model, [{"role": "user", "content": bench.ctx_prompt(t)}], 32)
        out.append({"target": t, "ok": "ZX-4471-QP" in r["text"].upper(), "pt": r["usage"].get("prompt_tokens"), "wall": round(r["wall"], 1)})
    except Exception as e:
        out.append({"target": t, "error": repr(e)[:200]})
    print(json.dumps(out[-1]), flush=True)
print(json.dumps({"mem": bench.mem().get("swap")}))
