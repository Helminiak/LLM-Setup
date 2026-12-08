#!/usr/bin/env python3
"""Controlled single-variable probe against one llama-server lane.

Measures prefill/decode/ttft from the server's own timings plus wall clock,
and records whether thinking content is returned separately or inline.
No grading here: this is an instrument-characterisation probe, not an
acceptance test.
"""
import json, sys, time, urllib.request, argparse

def post(url, body, timeout=1800):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    return d, time.monotonic() - t0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--max-tokens", type=int, default=512)
    ap.add_argument("--reasoning-effort", default="high")
    ap.add_argument("--pad-tokens", type=int, default=0,
                    help="approx prompt padding length in words")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    filler = ""
    if a.pad_tokens:
        filler = ("The following is an authorized synthetic reference fixture for a "
                  "timestamp-alignment routine: ") + (" market replay tick ordinal " * (a.pad_tokens // 4))

    body = {
        "model": a.model,
        "messages": [{"role": "user", "content":
            filler + "\n\nWrite a Python function `align_ts(ticks, anchor_ns)` that "
            "converts monotonic tick counters to absolute nanosecond timestamps, "
            "preserving order and rejecting non-monotonic input with ValueError. "
            "Output only one ```python block."}],
        "temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0,
        "max_tokens": a.max_tokens,
        "reasoning_effort": a.reasoning_effort,
        "chat_template_kwargs": {"preserve_thinking": True},
        "stream": False, "cache_prompt": False,
    }
    url = f"http://127.0.0.1:{a.port}/v1/chat/completions"
    d, wall = post(url, body)
    ch = d["choices"][0]; m = ch.get("message") or {}; u = d.get("usage") or {}
    rc = m.get("reasoning_content") or m.get("reasoning") or ""
    content = m.get("content") or ""
    tim = d.get("timings") or {}
    rec = {
        "label": a.label, "port": a.port, "model": a.model,
        "ts": round(time.time(), 1),
        "max_tokens_requested": a.max_tokens,
        "reasoning_effort": a.reasoning_effort,
        "pad_words": a.pad_tokens,
        "wall_s": round(wall, 2),
        "prompt_tokens": u.get("prompt_tokens"),
        "completion_tokens": u.get("completion_tokens"),
        "reasoning_field_chars": len(rc),
        "content_chars": len(content),
        "finish_reason": ch.get("finish_reason"),
        "prompt_tps": tim.get("prompt_per_second"),
        "decode_tps": tim.get("predicted_per_second"),
        "ttft_ms": tim.get("prompt_ms"),
        "stop_type": tim.get("stop_type"),
        "content_head": content[:160],
        "reasoning_head": rc[:160],
        "content_has_think_tags": "thinking" in content[:400].lower() or content.strip().startswith("<"),
    }
    with open(a.out, "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(json.dumps(rec, indent=1))

if __name__ == "__main__":
    main()
