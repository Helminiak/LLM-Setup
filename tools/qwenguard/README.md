# qwenguard

Context-aware reasoning/completion allocator for the Qwen4 llama-server lanes.

## Why
llama.cpp cannot size an output budget from remaining context, and Hermes cannot either:
its provider hook `build_extra_body()` receives only model/base_url/reasoning_config/session_id,
never the messages or a token count. So a *fixed* `reasoning_budget_tokens` is unsafe in long
sessions: at ctx 131072 a 16384 reasoning budget plus a required answer exceeds the window once
the prompt grows, and `--no-context-shift` means it cannot be slid.

Measured failure that motivates this: uncapped reasoning produced
`finish_reason=length, completion_tokens=131008, wall=702.3s, no answer`.

## What it does
For each `POST /v1/chat/completions`:
1. asks the server for the exact input token count via `POST /v1/chat/completions/input_tokens`
3. computes `reasoning_budget_tokens` and `max_tokens` from real remaining context
4. returns HTTP 413 `insufficient_context` when the window cannot hold the answer reserve
5. writes one JSONL metrics record per request, including `finish_reason`,
   `completion_tokens` and an `incomplete` flag (true for `length`/`content_filter`)

A generation limit can still end a turn early even when budgets are sized correctly, so the guard
records `incomplete` explicitly. Verified live: a deliberately constrained run returned
`finish=length`, 8 chars of content, and the guard logged
`{"finish_reason":"length","completion_tokens":64,"incomplete":true}`.

Everything else is proxied unchanged. It never reconfigures or restarts the server.

## CRITICAL semantic (verified empirically)
`max_tokens` caps TOTAL generation, thinking included. Probe: `max_tokens=2048` on a hard task
returned `finish=length`, `completion_tokens=2048`, empty content - the entire budget went to
thinking. So reasoning must be carved OUT of `max_tokens`, never added to it. An earlier revision
of this guard got that wrong and would have starved the answer to ~48 tokens near the limit.

## Allocation rule

There is **no fixed completion ceiling**. Observed live completions reach 42,244 tokens; any
ceiling below that would truncate turns the incumbent currently completes. A client-supplied
`max_tokens` is clamped downward to the window and never raised.
```
remaining = ctx - prompt_tokens
reserve   = 8192 (answer) + 1024 (tool call, only when tools present)
max_tokens = min(32768, remaining)
if max_tokens - reserve < 256            -> 413 fail closed
reasoning  = clamp(requested or 16384, 256, min(16384, max_tokens - reserve))
answer_space = max_tokens - reasoning    # always >= reserve
```
Invariants (swept over all prompt sizes in tests):
`reasoning + reserve <= max_tokens <= remaining`.

Prompt tokens are obtained from `POST /v1/chat/completions/input_tokens`, which applies the real
chat template and counts messages + tools + template kwargs exactly as generation will. Verified on
this build: 2310 == usage.prompt_tokens; 38 == 38.

## Policy choice
Tokenizer/template failure => passthrough unchanged and logged loudly (availability), because
breaking inference on a transient upstream hiccup is worse than skipping one enforcement.
Insufficient context => fail closed (the whole point).

## Run
```
QG_UPSTREAM=http://127.0.0.1:18998 QG_PORT=19099 python3 qwenguard.py
```

## Tests
```
python3 test_alloc.py     # 26 boundary/unit assertions incl. full-context sweep
python3 test_server.py    # 23 end-to-end assertions against a mock llama-server
```
Verified against the real server: guard computed `prompt_tokens=2310`, llama-server reported
`usage.prompt_tokens == 2310` (exact), answer returned, `finish=stop`.


---

## 2026-12-07 — request-shape diagnostics, and a client-budget rejection bug fixed

### 1. `payload_shape` (new)
Every metrics record now carries a compact, privacy-preserving description of the request:

```
roles, content_parts {type: count}, n_content_lists, n_image_parts, text_chars,
n_tools, max_tokens_in
```

No prompt text is stored — `test_no_text_leaked` asserts this. This exists because a lane returned
`HTTP 400 Failed to tokenize prompt` to a Hermes worker and there was no way to tell *what shape*
the rejected request had. Guessing at the cause from the server-side `mtmd_tokenize` message alone
was unproductive; a logged shape makes the next occurrence diagnosable in one read.

### 2. Client-supplied budgets were being rejected (bug)
`allocate()` compared the caller's `max_tokens` against the *window-sizing* answer reserve (8192):

```python
max_tokens = min(window_cap, client_max_tokens)
reasoning_ceiling = max_tokens - reserve      # 2048 - 8192 = -6144
if reasoning_ceiling < min_reasoning: return {"ok": False, ...}
```

So a perfectly ordinary short turn — `max_tokens=2048` with 131,072 tokens of context free — was
answered with `413 insufficient_context`. Every normal Hermes turn supplies a budget of that order,
so deploying this guard unchanged would have rejected essentially all traffic.

Fixed by distinguishing the two constraints instead of conflating them:

- **window-constrained** (no client budget): keep the full answer reserve, so thinking cannot starve
  the reply.
- **client-constrained**: honour the caller's budget, never raise it, and bound the reserve by that
  budget — `reserve = min(reserve, max(0, max_tokens - min_reasoning))`.

Verified live through the proxy: `max_tokens=2048` now passes with
`action=clamp, reasoning_budget=256, answer_space=1792, finish=stop, incomplete=false`.
A genuinely impossible budget (`max_tokens=16`) is still rejected, and window exhaustion still fails
closed. `test_alloc_client_budget.py` pins all seven behaviours, including the regression.
