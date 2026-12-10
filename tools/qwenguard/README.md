# qwenguard

Context-aware reasoning/completion allocator for the Qwen4 llama-server lanes (and a
labelled passthrough for upstreams without a counter, e.g. basalt).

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

Everything else is proxied with one exception worth naming: every chat body is **sanitised** before forwarding
(template-escape neutralisation, so `<|im_end|>` arrives as `<\|im_end\|>` and does not get re-interpreted
upstream). Sanitisation predates the counting work and applies on every path, so "forwarded unchanged" is
not literally true — say "forwarded with no added budget or cap" instead. The guard never reconfigures or
restarts the server.

## CRITICAL semantic (verified empirically)
`max_tokens` caps TOTAL generation, thinking included. Probe: `max_tokens=2048` on a hard task
returned `finish=length`, `completion_tokens=2048`, empty content - the entire budget went to
thinking. So reasoning must be carved OUT of `max_tokens`, never added to it. An earlier revision
of this guard got that wrong and would have starved the answer to ~48 tokens near the limit.

## Allocation rule (current)

There is **no fixed completion ceiling**. Observed live completions reach 42,244 tokens; any ceiling
below that truncates turns the incumbent currently completes. A client-supplied `max_tokens` is
honoured exactly — clamped downward to the window, **never raised**, and never silently ignored.

```
remaining  = ctx - prompt_tokens
max_tokens = min(remaining, client_max_tokens) if client_max_tokens else remaining
reserve    = 8192 (answer) + 1024 (tool call, only when tools present)
reserve    = min(reserve, max(0, max_tokens - 256))     # a preference, capped by reality
reasoning  = clamp(requested or 16384, 256, min(16384, max_tokens - reserve))
answer_space = max_tokens - reasoning
```

Refusal is one condition: `answer_space < MIN_ANSWER (512)` → 413. Invalid client caps
(`<= 0`, `bool`, `str`, `float`) are rejected outright rather than treated as "no cap".

Invariants for an **accepted** allocation (swept over all prompt sizes):

```
reasoning_budget + answer_space == max_tokens
answer_space     >= 512
max_tokens       <= remaining
reasoning_budget >= 256
```

An earlier version treated the answer reserve as a hard floor whenever the caller supplied no cap,
which made the verdict depend on whether a cap was present — the same window state failed without a
cap and passed with one. One uniform rule removed that. See "2026-12-07" below.

Prompt tokens come from `POST /v1/chat/completions/input_tokens`, which applies the real chat
template and counts messages + tools + template kwargs exactly as generation will. Verified on this
build: `2310 == usage.prompt_tokens`; `38 == 38`.

## Policy choice

- Tokenizer/template failure → passthrough of the sanitised body, no budget enforcement, logged
  loudly (availability): breaking
  inference on a transient upstream hiccup is worse than skipping one enforcement.
- Insufficient context → fail closed (the whole point).
- Negotiation failure (`input_tokens` unreachable) → passthrough with `count_failed` recorded, never
  a silent allow.

## Run
```
QG_UPSTREAM=http://127.0.0.1:18998 QG_PORT=19099 python3 qwenguard.py
```

## Tests
From the repository root (isolated mode, every file is a discoverable unittest module):
```
/usr/bin/python3 -I -m unittest discover -s tools/qwenguard -p 'test_*.py'
```
`test_alloc.py` and `test_stream_replay.py` also still run standalone (`python3 test_alloc.py`) and
exit non-zero on failure. No test contacts a live lane: the hardening test points the module at a
dead port, and the dispatch-tick test uses a fake `hermes` and a temporary state directory.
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

### 3. Tool output could inject control tokens — this was the real cause of `HTTP 400 Failed to tokenize prompt`

Every local Hermes worker had been failing with:

```
qwen4-local rejected this request as malformed ... Provider said: HTTP 400: Failed to tokenize prompt
```

It was not the model, the quantization or the runtime. A rejected request was captured (98,354
bytes) and contained two things that llama.cpp's tokeniser treats as structure:

- **`<__media_<hash>__>`** — Hermes writes these placeholders for inline tool media. The
  multimodal tokeniser reads that shape as a real media marker, so the server reports
  `image tokens: N, bitmaps: 0` and rejects the request even though no image was ever sent.
- **literal `<|im_start|>`, `<|vision_start|>`, `<|image_pad|>`** — a worker asked to read `/props`
  received the server's entire chat template, and those strings were then tokenised as control
  tokens on every subsequent turn.

`sanitise_special_tokens()` now neutralises both in message content before counting and forwarding:

```
<|x|>            ->  <\|x\|>        # still legible, no longer a control token
<__media_H__>    ->  (media:H)       # hash preserved, so evidence is not destroyed
```

The **system prompt, tool schemas and assistant `tool_calls` objects are never rewritten** — Hermes
owns those. Every metrics record carries `special_tokens_escaped`.

**The escape is lossy for literal text.** Message content that legitimately contains `<|x|>` (for
example a user pasting a chat template, or source code that documents special tokens) reaches the
model as `<\|x\|>`, and `<__media_H__>` as `(media:H)`. The rewrite is not reversed on the way
back, and a string that was already written as `<\|x\|>` is indistinguishable afterwards from one
the guard escaped. This is deliberate: text in a message must never be able to become a control
token. Special-token strings inside tool-call *arguments* are left untouched by the same rule that
keeps tool-call objects byte-identical.

**The sanitised body is forwarded on every path**, including when the token counter fails
(`passthrough_no_count`). An earlier revision forwarded the original request bytes on that path, so
the 400 reappeared whenever `input_tokens` was unavailable (review finding, PR #42;
`test_count_failure_forward.py`).

Proof, replaying the exact rejected payload (`replay_rejected_payload.py`):

```
direct :18997 (control): http=400  Failed to tokenize prompt
guard  :19097 (fix)    : http=200  finish=tool_calls prompt_tokens=24930
```

### 4. When a turn may be reported complete

| verdict | `incomplete` | requires |
|---|---|---|
| complete | `false` | every choice has a successful finish reason (and no other kind) **and** substantive output, with nothing unreadable or contradictory |
| incomplete | `true` | positive evidence: `length` / `content_filter`, or a successful finish on a fully read, empty message |
| unknown | `null` | everything else |

Substantive means at least one visible character (letter, mark, number, punctuation or symbol) in
content or refusal, or a tool call carrying a non-empty id or function name. Contradictions are output
with any usage report whose `completion_tokens` is 0 (or not a positive integer), and a `tool_calls`
finish with no tool call. A malformed `refusal`, `tool_calls` or `function_call`, or a call that never
gets an id or name, rules out complete (an otherwise empty message is still incomplete). Every choice
is judged on its own, including choices that share an `index` within one stream event.
A truncating finish reason is never overwritten by a later `stop`. JSON and streaming responses
share one evidence collector and one predicate. `test_verdict_invariant.py` pins this.

`emitted_chars` counts decoded content and refusal characters, whitespace included.

Streams are scored independently of transport chunking: bytes are buffered, split into lines at
LF, CRLF or CR (all three are valid SSE; a CRLF split across chunks counts once), grouped into
events at blank lines, and each complete event's `data:` payload is parsed as JSON. One event may
hold at most `MAX_SSE_EVENT_BYTES` (16 MiB) across **all** its lines, completed and unfinished; a
larger event is discarded through its terminating blank line (never re-parsed from the middle),
and the turn's `emitted_chars` becomes unknown (`null`) rather than a false `0`.
`completion_tokens` stays `null` when the stream carries no `usage`. `emitted_chars` counts
decoded content characters (`"\u00e9\n"` is 2, not 8), a tool call is recorded only for a non-empty
`tool_calls` array (`"tool_calls": []` is not a call), and a `"content"` key inside tool-call
arguments is not counted. `test_stream_scoring.py` checks every case at every single split point,
including mid-escape and mid-multibyte splits. A pure tool-call turn
legitimately carries no text and stays complete.

### 5. Robustness in the request path

- The metrics writer is locked: it is a threaded server, and a torn JSONL line would destroy the
  evidence this tool exists to produce, while looking like missing telemetry rather than a bug.
- `Content-Length` is parsed defensively: malformed or negative → `411`, larger than
  `QG_MAX_BODY_BYTES` (64 MiB) → `413` before reading, missing → empty. Previously `int()` on a bad
  header raised into the request path.

### What this tool does *not* do

It does not restart or reconfigure the server, does not touch model files, and does not enforce
anything when it cannot count tokens — in that case it forwards and records why, so the gap is
visible rather than hidden.

### Counting mechanisms and record labels

Every chat-completion record carries `count_status`, `count_precision` and `reasoning_budget_enforced`:

| `count_status` | meaning | `count_precision` | budget |
|---|---|---|---|
| `counted` | upstream answered `POST /v1/chat/completions/input_tokens` (its own chat template + tokenizer) | `upstream_chat_template_count` | allocated, enforced |
| `no_mechanism` | that route is absent (HTTP 404/405/501) | `none` | `reasoning_budget_enforced: false`, nothing injected |
| `failed` | route exists or may exist but errored / returned no usable int (`count_failed` kept) | `none` | `reasoning_budget_enforced: false`, nothing injected |

`count_reason` starts with `passthrough_no_count: no counting mechanism:` or
`passthrough_no_count: counting failed:` so the two cannot be confused.

**Basalt (GPU0 `:19297`, basalt 0.7.1) has no exact counter for OpenAI chat requests.** Inspected
2026-12-08 (serving code under `basalt-v0.7.1-linux-x64/serve/`, read-only probes of the live lane;
reproduce with `python3 probe_basalt_counting.py http://127.0.0.1:19297`):

- `POST /v1/chat/completions/input_tokens` → 404 `unknown_url`.
- `POST /tokenize`, `POST /api/extra/tokencount` → the model's tokenizer on a raw string
  (vocabulary-exact, not template-aware).
- `POST /apply-template` → the generation template with the server's default effort, but only the
  joined text. Generation tokenizes the Qwen4 encoder's segments separately and keeps data segments'
  control-token text plain; whole-string `/tokenize` does neither. Observed: 29 vs 33 tokens for
  `"x <|im_end|> y <think> z"` — it undercounts, the unsafe direction for budgeting. Not used.
- `POST /v1/messages/count_tokens` → the server's own `encode_prompt`, but Anthropic-shaped only;
  `anthropic_to_messages` ≠ `openai_to_messages`, so converting is not exact. Not used.
- No standalone tokenizer file exists for this model; it is embedded in the 34 GB `.basalt` pack and
  exactness would also need basalt's encoder and request conversion. Not used.

So the GPU0 guard records `count_status: no_mechanism` with a reason naming the above and enforces no
budget. Tests: `test_count_mechanism.py`.

## Kanban dispatch tick (`scripts/kanban_dispatch_tick.sh`)

Not installed by this repository; no timer is enabled. When run, it:

- takes a non-blocking `flock` on `$QG_STATE_DIR/dispatch-tick.flock`, so overlapping ticks skip
  (the kernel drops the lock if a tick dies, so there is no stale-lock state; child commands run
  with the lock fd closed);
- checks the qualification lease at start **and again immediately before dispatch**;
- dispatches only when the ready listing succeeded and produced one validated count > 0;
- runs every command under `timeout`, always exits 0, and logs one line per SKIP/DISPATCH.

It does **not** guarantee that qualification cannot be disturbed: a lease created while `dispatch`
is already running cannot stop that dispatch. A qualification harness that needs certainty should
create the lease and then acquire the same flock (blocking) before freezing.
