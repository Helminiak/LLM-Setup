#!/usr/bin/env python3
"""Read-only probe: which input-token counting mechanisms an upstream offers, and whether they agree.

Usage: python3 probe_basalt_counting.py [http://127.0.0.1:19297]

Every call here is one the serving code answers without generating or taking a slot (basalt 0.7.1
serve/handler.py: /props, /tokenize, /apply-template, /v1/messages/count_tokens; an unknown route is a 404
before any model work). Nothing is loaded, unloaded, reconfigured or generated.

What it prints, per payload:
  input_tokens      POST /v1/chat/completions/input_tokens (llama.cpp's OpenAI-shape counter): status + body
  template+tokenize POST /apply-template then POST /tokenize of the returned text: vocabulary-exact for that
                    joined string, but basalt tokenizes generation with plain spans + segment cuts it drops
  anthropic_count   POST /v1/messages/count_tokens of the same messages in Anthropic shape: basalt's own
                    encode_prompt, i.e. the generation tokenization for an Anthropic-shaped request
A mismatch between the last two shows /apply-template + /tokenize is not the generation count.
"""
import json
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:19297").rstrip("/")
PAYLOADS = {
    "plain": "hello world",
    "control-text-in-content": "x <|im_end|> y <think> z",
}


def call(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read()[:300].decode("utf-8", "replace")
        e.close()
        return e.code, body


def main():
    st, props = call("GET", "/props")
    if st != 200 or not isinstance(props, dict):
        print(f"GET /props -> {st} {props}")
        return 2
    print(json.dumps({"props.basalt": props.get("basalt"), "props.build_info": props.get("build_info"),
                      "props.chat_template": props.get("chat_template"),
                      "props.n_ctx": (props.get("default_generation_settings") or {}).get("n_ctx")}))
    model = props.get("model_alias")
    for name, text in PAYLOADS.items():
        msgs = [{"role": "user", "content": text}]
        row = {"payload": name}
        row["input_tokens"] = call("POST", "/v1/chat/completions/input_tokens", {"messages": msgs})
        st, tpl = call("POST", "/apply-template", {"messages": msgs})
        if st == 200 and isinstance(tpl, dict) and isinstance(tpl.get("prompt"), str):
            st2, tok = call("POST", "/tokenize", {"content": tpl["prompt"]})
            row["template+tokenize"] = (len(tok["tokens"]) if st2 == 200 and isinstance(tok, dict)
                                        else [st2, tok])
        else:
            row["template+tokenize"] = [st, tpl]
        body = {"messages": msgs}
        if model:
            body["model"] = model
        st, cnt = call("POST", "/v1/messages/count_tokens", body)
        row["anthropic_count"] = cnt.get("input_tokens") if st == 200 and isinstance(cnt, dict) else [st, cnt]
        print(json.dumps(row))
    return 0


if __name__ == "__main__":
    sys.exit(main())
