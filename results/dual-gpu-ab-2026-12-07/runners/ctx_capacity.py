#!/usr/bin/env python3
"""Maximum demonstrated context capacity: near-window retrieval with a unique needle.

Reports the actual prompt token count as measured by the server, the prefill
throughput, and whether the needle at the far end was retrieved. A failure here
is a capacity finding, not a silent pass.
"""
import json, sys, time, urllib.request

def build_prompt(approx_tokens, needle):
    row = ("Archive row {i:06d}: interval auction depth frame lunar epoch archive "
           "spread ledger bridge session ladder copper replay epoch. ")
    unit = len(row.format(i=0).split())          # words per row
    # ~1.3 tokens/word for this text; size rows so total lands near the target
    rows = int(approx_tokens / (unit * 1.3))
    body = []
    for i in range(rows):
        body.append(row.format(i=i))
    insert_at = int(rows * 0.97)
    body.insert(insert_at, f"\nREFERENCE CODE: {needle}\n")
    body.append("\n\nQuestion: what is the REFERENCE CODE stated in the archive above? "
                "Reply with the code only, exactly as written.\n")
    return "".join(body)

def run(port, model, target, needle, out):
    prompt = build_prompt(target, needle)
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0, "top_p": 1.0, "top_k": 1, "max_tokens": 2048,
            "reasoning_effort": "high", "stream": False, "cache_prompt": False}
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=3600) as r:
            d = json.load(r)
    except Exception as e:
        rec = {"port": port, "target": target, "error": f"{type(e).__name__}: {e}"}
        print(json.dumps(rec)); open(out, "a").write(json.dumps(rec) + "\n"); return
    wall = time.monotonic() - t0
    ch = d["choices"][0]; m = ch.get("message") or {}; u = d.get("usage") or {}
    tim = d.get("timings") or {}
    content = (m.get("content") or "").strip()
    rec = {"port": port, "model": model, "target_tokens": target,
           "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"),
           "needle": needle, "retrieved": needle in content, "answer_head": content[:80],
           "wall_s": round(wall, 1), "prefill_tps": tim.get("prompt_per_second"),
           "decode_tps": tim.get("predicted_per_second"), "finish": ch.get("finish_reason"),
           "error": None}
    open(out, "a").write(json.dumps(rec) + "\n")
    print(json.dumps(rec))

if __name__ == "__main__":
    port, model, target, needle, out = sys.argv[1:6]
    run(int(port), model, int(target), needle, out)
