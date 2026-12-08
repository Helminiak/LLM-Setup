"""Deterministic probe: identical prompt, greedy decoding, so output is a fingerprint of weights."""
import hashlib
import json
import sys
import urllib.request

port = sys.argv[1] if len(sys.argv) > 1 else "18999"
model = sys.argv[2] if len(sys.argv) > 2 else "gsq-iq3s-lora-v4"

PROMPT = ("Implement a Python function `def merge(a, b)` that merges two sorted lists into one "
          "sorted list without using sorted(). Return only the code.")

payload = {
    "model": model,
    "messages": [{"role": "user", "content": PROMPT}],
    "max_tokens": 1200,
    "temperature": 0.0,
    "top_k": 1,
    "seed": 1234,
    "stream": False,
}

req = urllib.request.Request(
    f"http://127.0.0.1:{port}/v1/chat/completions",
    data=json.dumps(payload).encode(),
    headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=600) as r:
    d = json.load(r)
text = d["choices"][0]["message"]["content"] or ""
u = d.get("usage") or {}
digest = hashlib.sha256(text.encode()).hexdigest()
print(f"model={d.get('model')} completion_tokens={u.get('completion_tokens')} "
      f"finish={d['choices'][0].get('finish_reason')}")
print(f"sha256(text)={digest}")
print("--- first 200 chars ---")
print(text[:200])
