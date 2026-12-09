#!/usr/bin/env python3
"""Exact prompt-token counting for both lanes, via the engine's own template + tokenizer.

Why this exists: QwenGuard currently estimates prompt size. On GPU1's llama.cpp lane it can call
`/input_tokens` and be exact; on GPU0's Basalt engine that endpoint 404s, so every GPU0 request is counted
approximately - measured at 23.6 % low on a tool-heavy conversation before the tool_calls fix, and still
approximate afterwards. Both engines DO expose `/apply-template` and `/tokenize`, so the exact count is two
calls:

    POST /apply-template {messages, tools?}  -> {"prompt": "<the serialised prompt the engine will build"}
    POST /tokenize       {"content": prompt} -> {"tokens": [...]}

That covers chat-template expansion, the engine's own reasoning-effort preamble, tool schemas and special
tokens by construction rather than by margin.

Not wired into QwenGuard yet: the guard is frozen for the endurance interval. This module is the tested
piece that the wiring will call.

CLI (read-only; used to compare against a live completion's usage.prompt_tokens):
    exact_count.py --base http://127.0.0.1:19297 --text "hello" [--model qwen4-35b-a3b]
"""
import argparse
import json
import sys
import urllib.error
import urllib.request


class CountUnavailable(RuntimeError):
    """The engine could not produce an exact count; the caller must fall back, visibly."""


def _post(base, path, payload, timeout):
    req = urllib.request.Request(base.rstrip("/") + path,
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def exact_prompt_tokens(base, messages, tools=None, template_kwargs=None, timeout=20):
    """Return the exact number of tokens the engine will read for these messages.

    Raises CountUnavailable if either call fails, so a caller can fall back deliberately and record it -
    never silently, and never by forwarding blind.
    """
    payload = {"messages": messages}
    if tools:
        payload["tools"] = tools
    if template_kwargs:
        payload["chat_template_kwargs"] = template_kwargs
    try:
        applied = _post(base, "/apply-template", payload, timeout)
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError) as e:
        raise CountUnavailable(f"/apply-template failed: {type(e).__name__}: {e}") from e
    prompt = applied.get("prompt")
    if not isinstance(prompt, str) or not prompt:
        raise CountUnavailable(f"/apply-template returned no prompt: {str(applied)[:120]}")
    try:
        tok = _post(base, "/tokenize", {"content": prompt}, timeout)
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError) as e:
        raise CountUnavailable(f"/tokenize failed: {type(e).__name__}: {e}") from e
    tokens = tok.get("tokens")
    if not isinstance(tokens, list) or not tokens:
        raise CountUnavailable(f"/tokenize returned no tokens: {str(tok)[:120]}")
    return len(tokens)


def actual_prompt_tokens(base, messages, model, tools=None, template_kwargs=None, timeout=120):
    """Ground truth: what the engine reports for the same messages in a real completion (max_tokens=1)."""
    payload = {"model": model, "messages": messages, "max_tokens": 1, "temperature": 0}
    if tools:
        payload["tools"] = tools
    if template_kwargs:
        payload["chat_template_kwargs"] = template_kwargs
    d = _post(base, "/v1/chat/completions", payload, timeout)
    return (d.get("usage") or {}).get("prompt_tokens")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19297")
    ap.add_argument("--text", default="hello")
    ap.add_argument("--model", default=None)
    a = ap.parse_args(argv)
    messages = [{"role": "user", "content": a.text}]
    try:
        exact = exact_prompt_tokens(a.base, messages)
    except CountUnavailable as e:
        print(json.dumps({"error": str(e)}))
        return 2
    out = {"base": a.base, "exact_prompt_tokens": exact}
    if a.model:
        try:
            out["reported_prompt_tokens"] = actual_prompt_tokens(a.base, messages, a.model)
        except Exception as e:
            out["reported_error"] = f"{type(e).__name__}: {e}"
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
