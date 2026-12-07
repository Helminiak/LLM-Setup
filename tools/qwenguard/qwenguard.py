#!/usr/bin/env python3
"""qwenguard - context-aware reasoning/completion allocator for Qwen4 llama-server.

Sits in front of one llama-server. Before forwarding a chat completion it:
  1. asks the server for the exact input token count via
     POST /v1/chat/completions/input_tokens (no estimation, no local tokenising)
  3. sizes reasoning_budget_tokens and max_tokens from real remaining context
  4. fails closed (413) when the window cannot hold a meaningful continuation
  5. logs one JSONL metrics record per request

Transparent for everything else. Never restarts or reconfigures the server.
"""
import http.server, json, socketserver, sys, threading, time, urllib.request, urllib.error, os

UPSTREAM = os.environ.get("QG_UPSTREAM", "http://127.0.0.1:18998")
LISTEN_PORT = int(os.environ.get("QG_PORT", "19099"))
METRICS = os.environ.get("QG_METRICS", "/home/joe/.local/state/inference-research/qwen4-p0-20261206/qwenguard.jsonl")


_METRICS_LOCK = threading.Lock()


def log_record(rec):
    """Append one JSONL metrics record. Never raises into the request path.

    The server is a ThreadingTCPServer, so concurrent requests can reach this at the same time.
    Held under a lock: a torn line in the metrics file would silently destroy the evidence this
    whole control exists to produce, and that failure would look like missing telemetry rather
    than a bug. See test_metrics_concurrency.py.
    """
    try:
        d = os.path.dirname(METRICS)
        if d:
            os.makedirs(d, exist_ok=True)
        line = json.dumps(rec) + "\n"
        with _METRICS_LOCK:
            with open(METRICS, "a") as f:
                f.write(line)
    except Exception as e:
        # Dropping this silently loses the only record of an incomplete verdict, which is exactly the
        # evidence an operator would later need. Fall back to stderr so it lands in the service journal,
        # including the salient part of the record - otherwise the log says "metrics failed" but not
        # what was lost.
        #
        # Deliberately NOT time-throttled: this is a single-slot service, so at most one request is in
        # flight and the volume cannot flood anything; journald already rate-limits. Suppressing a
        # distinct verdict for 60 s to save a handful of lines would trade away the evidence that
        # matters most. A metrics failure still must never alter the inference result.
        try:
            kept = {k: rec.get(k) for k in
                    ("action", "incomplete", "incomplete_reason", "finish_reason", "model")
                    if k in rec}
            sys.stderr.write("qwenguard: metrics write failed (%s): %s | lost %s\n"
                             % (type(e).__name__, e, json.dumps(kept, sort_keys=True)))
            sys.stderr.flush()
        except Exception:
            pass

RESERVE_ANSWER = int(os.environ.get("QG_RESERVE_ANSWER", "8192"))
RESERVE_TOOLCALL = int(os.environ.get("QG_RESERVE_TOOLCALL", "1024"))
MIN_VIABLE = int(os.environ.get("QG_MIN_VIABLE", "256"))
MAX_REASONING = int(os.environ.get("QG_MAX_REASONING", "16384"))
MIN_REASONING = int(os.environ.get("QG_MIN_REASONING", "256"))
MAX_COMPLETION = (int(os.environ["QG_MAX_COMPLETION"])
                  if os.environ.get("QG_MAX_COMPLETION") else None)  # None = window is the only cap


def _post(path, payload, timeout=60):
    req = urllib.request.Request(
        UPSTREAM + path, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _ctx_size():
    try:
        with urllib.request.urlopen(UPSTREAM + "/props", timeout=20) as r:
            d = json.load(r)
        n = (d.get("default_generation_settings") or {}).get("n_ctx")
        if isinstance(n, int) and n > 0:
            return n
    except Exception:
        pass
    return None


def count_prompt_tokens(body):
    """Exact prompt token count via the worker's own chat-completions counter.

    Uses POST /v1/chat/completions/input_tokens: the server applies the real chat
    template and counts messages + tools + template kwargs exactly as generation will.
    Avoids the template/tokenize mismatch of rendering the prompt ourselves.
    Verified against this build: returns 2310 where usage.prompt_tokens was 2310.
    """
    # Forward EVERY template-affecting field, not a hand-picked subset: omitting one
    # (e.g. reasoning_effort) makes the count disagree with what generation will see.
    TEMPLATE_AFFECTING = (
        "messages", "tools", "chat_template_kwargs", "add_generation_prompt",
        "tool_choice", "reasoning_effort", "enable_thinking", "thinking_budget",
        "parallel_tool_calls", "response_format",
    )
    req = {k: body[k] for k in TEMPLATE_AFFECTING if k in body}
    if not isinstance(req.get("messages"), list) or not req["messages"]:
        return None, "no messages"
    if body.get("model"):
        req["model"] = body["model"]
    try:
        out = _post("/v1/chat/completions/input_tokens", req, timeout=60)
    except Exception as e:
        return None, f"input_tokens failed: {e}"
    n = out.get("input_tokens") if isinstance(out, dict) else None
    if not isinstance(n, int) or n < 0:
        return None, "input_tokens returned no count"
    return n, None


import re as _re

INCOMPLETE_REASONS = {"length", "content_filter"}
# Reasons that DO mean a normal, complete turn. Anything outside both sets is treated as unknown
# rather than complete: a finish_reason we do not recognise is not evidence that the turn finished.
COMPLETE_REASONS = {"stop", "tool_calls", "function_call", "end_turn", "eos"}


def _has_tool_calls(msg):
    """True only for a NON-EMPTY LIST of tool calls.

    A truthy non-list - the string "not a list", a dict, a number - is malformed data, not evidence
    that the model called a tool. Treating it as a tool call lets a response carrying no text and no
    real tool call pass as complete, which is the false-success class this guard exists to prevent.
    The streaming path already tested `isinstance(tc, list) and len(tc) > 0`; this makes the JSON path
    agree with it instead of using bare truthiness.
    """
    tc = (msg or {}).get("tool_calls")
    if not isinstance(tc, list):
        return False
    # A non-empty list is not enough: [[]], [{}], ["x"] are malformed, not tool calls. Require at
    # least one non-empty dict, which is what a real call looks like.
    return any(isinstance(x, dict) and bool(x) for x in tc)


def _mark(fr, ct, content_chars=None, has_tool_calls=False):
    """(finish_reason, completion_tokens, incomplete, why).

    Missing finish_reason is unknown, not success. A turn that stops having emitted no
    content and no tool call is also not success: it is an empty final response, which is
    indistinguishable from a completed turn if you trust finish_reason alone. Independent
    review (Codex, 2026-12-07) reproduced exactly that on the response scanner.
    """
    if fr is None:
        return fr, ct, None, None
    if fr in INCOMPLETE_REASONS:
        return fr, ct, True, f"finish_reason={fr}"
    if not has_tool_calls and content_chars is not None and content_chars == 0:
        return fr, ct, True, "empty_final_content"
    if fr in COMPLETE_REASONS:
        return fr, ct, False, None
    # Recognised as neither a completion nor a truncation. Reporting success here would mean
    # asserting a turn finished on the strength of a token we do not understand.
    return fr, ct, None, f"unrecognised_finish_reason={fr}"


def _content_len(content):
    """Substantive text length of a message content field.

    A list of parts is the multimodal form. len(list) is NOT its character count: an empty list is
    zero content, and a list of empty text parts is also zero content. Counting the list itself made
    an empty array look like one character of output, which is how a blank response could be scored
    complete.
    """
    # Whitespace is not an answer. A model that returns " \n" with finish_reason=stop has emitted
    # nothing substantive, and counting the raw length let that pass as a completed turn - a
    # false-complete path independent of the empty-content case.
    if isinstance(content, str):
        return len(content.strip())
    if isinstance(content, list):
        total = 0
        for part in content:
            if isinstance(part, str):
                total += len(part.strip())
            elif isinstance(part, dict):
                t = part.get("text")
                if isinstance(t, str):
                    total += len(t.strip())
        return total
    return 0


def _scan_json(obj):
    """Return (finish_reason, completion_tokens, incomplete, why, content_chars).

    `incomplete` is three-valued for the whole response, and the WORST verdict wins:

        True   some choice is definitive evidence of an incomplete turn (length, filter, empty)
        None   no choice is definitively incomplete, but some choice could not be judged at all
               (missing or unrecognised finish reason, unreadable choice) - not verified complete
        False  every choice was inspected and judged complete

    Precedence matters: taking the first choice's verdict (or only tracking `True`) lets a clean first
    choice mask an unjudged later one and report "false", i.e. verified complete, on the strength of a
    different choice. That is the false-success class this guard exists to prevent.
    """
    try:
        u = obj.get("usage") or {}
        choices = obj.get("choices")
        if not isinstance(choices, list) or not choices:
            return None, u.get("completion_tokens"), None, "no_choices", 0
        incomplete_v = None
        unknown_v = None
        verdicts = []
        n_out = 0
        for ch in choices:
            if not isinstance(ch, dict):
                unknown_v = unknown_v or (None, None, None, "unreadable_choice")
                continue
            msg = ch.get("message")
            if not isinstance(msg, dict):
                msg = {}
            n = _content_len(msg.get("content"))
            # A refusal is a substantive answer even though content is null.
            if msg.get("refusal"):
                n = max(n, len(str(msg.get("refusal"))))
            n_out = max(n_out, n)
            fr_, ct_, inc_, why_ = _mark(ch.get("finish_reason"), u.get("completion_tokens"),
                                         n, _has_tool_calls(msg))
            verdicts.append((fr_, ct_, inc_, why_))
            if inc_ is True and incomplete_v is None:
                incomplete_v = (fr_, ct_, True, why_)
            elif inc_ is None and unknown_v is None:
                unknown_v = (fr_, ct_, None, why_)
        if incomplete_v is not None:
            chosen = incomplete_v
        elif unknown_v is not None:
            chosen = unknown_v
        elif verdicts:
            chosen = verdicts[0]
        else:
            chosen = (None, None, None, "unreadable_choice")
        return chosen[0], chosen[1], chosen[2], chosen[3], n_out
    except Exception:
        return None, None, None, None, None


def _scan_stream(tail, content_chars=None, has_tool_calls=False):
    """finish_reason/completion_tokens from a complete SSE byte sequence, parsed event by event.

    Uses the same event parser as the live handler (_accumulate). content_chars/has_tool_calls are
    supplied by the caller, which accumulated them over the whole stream.
    """
    st = _new_stream_state()
    _accumulate(tail, st)
    _accumulate_finish(st)
    fr_, ct_, inc_, why_ = _mark(st["finish_reason"], st["completion_tokens"],
                                 content_chars, has_tool_calls)
    return fr_, ct_, inc_, why_, content_chars


# Largest single SSE event we will hold while looking for its terminating blank line, counted as
# the bytes of ALL its lines (completed and unfinished, terminators excluded). A real
# chat-completions delta is a few hundred bytes; anything past this is not a stream we can score.
MAX_SSE_EVENT_BYTES = 16 * 1024 * 1024

_LINE_END = _re.compile(rb"\r\n|\r|\n")


def _new_stream_state():
    return {"chars": 0, "tool_calls": False, "finish_reason": None,
            "completion_tokens": None, "overflow": False,
            "_line": bytearray(),    # unfinished line (kept only while not discarding)
            "_line_len": 0,          # length of the unfinished line, even when its bytes are dropped
            "_data": [],             # completed data: values of the current event
            "_event_bytes": 0,       # bytes of the current event's COMPLETED lines
            "_skip_lf": False,       # previous chunk ended on CR: a leading LF is its CRLF partner
            "_discard": False}       # inside an oversized event: drop everything to its blank line


def _apply_event(data_lines, state):
    """Score one complete SSE event: parse its JSON and count only what the payload means."""
    if not data_lines:
        return
    payload = "\n".join(data_lines).strip()
    if not payload or payload == "[DONE]":
        return
    try:
        obj = json.loads(payload)
    except Exception:
        return
    if not isinstance(obj, dict):
        return
    u = obj.get("usage")
    if isinstance(u, dict) and isinstance(u.get("completion_tokens"), int):
        state["completion_tokens"] = u["completion_tokens"]
    choices = obj.get("choices")
    if not isinstance(choices, list):
        return
    for ch in choices:
        if not isinstance(ch, dict):
            continue
        fr = ch.get("finish_reason")
        if isinstance(fr, str) and fr:
            state["finish_reason"] = fr
        for key in ("delta", "message"):
            d = ch.get(key)
            if not isinstance(d, dict):
                continue
            c = d.get("content")
            if isinstance(c, str):
                state["chars"] += len(c)          # decoded text, not escaped JSON bytes
            # Same rule as the JSON path: a non-empty list of empty/malformed members is not a call.
            if _has_tool_calls(d):
                state["tool_calls"] = True


def _ensure_state(state):
    if "_line" not in state:
        for k, v in _new_stream_state().items():
            state.setdefault(k, v)


def _overflow(state):
    """Abandon the current event; resume only after its terminating blank line."""
    state["overflow"] = True
    state["_discard"] = True
    state["_data"] = []
    state["_line"] = bytearray()
    state["_event_bytes"] = 0


def _end_event(state):
    if not state["_discard"]:
        _apply_event(state["_data"], state)
    state["_data"] = []
    state["_event_bytes"] = 0
    state["_discard"] = False


def _complete_line(state):
    """Called at each line terminator with the line held in state."""
    n = state["_line_len"]
    line = bytes(state["_line"])
    state["_line"] = bytearray()
    state["_line_len"] = 0
    if n == 0:                                     # blank line terminates the event
        _end_event(state)
        return
    if state["_discard"]:
        return
    state["_event_bytes"] += n
    if line.startswith(b":"):                      # SSE comment
        return
    text = line.decode("utf-8", "replace")         # a complete line: no split multibyte sequence
    field, _, value = text.partition(":")
    if field == "data":
        state["_data"].append(value[1:] if value.startswith(" ") else value)


def _append_to_line(piece, state):
    if not piece:
        return
    state["_line_len"] += len(piece)
    if state["_discard"]:
        return
    if state["_event_bytes"] + state["_line_len"] > MAX_SSE_EVENT_BYTES:
        _overflow(state)                           # never hold more than the bound
        return
    state["_line"] += piece


def _accumulate(chunk, state):
    """Score streamed output independently of transport chunk boundaries.

    Lines end at LF, CRLF or CR (the SSE spec allows all three), recognised across chunk
    boundaries: a CR at the end of one chunk ends the line, and a leading LF in the next chunk is
    treated as the second half of that CRLF. Only complete lines are decoded, so a chunk boundary
    inside a JSON escape, a multibyte UTF-8 sequence or a JSON string cannot change the count.
    Each complete event is parsed as JSON; content is counted as decoded text and a tool call is
    recorded only for a non-empty tool_calls array.

    An event whose lines together exceed MAX_SSE_EVENT_BYTES is abandoned: content becomes
    unobservable (overflow) and everything up to that event's blank line is discarded.
    """
    _ensure_state(state)
    if not chunk:
        return
    start = 0
    if state["_skip_lf"]:
        state["_skip_lf"] = False
        if chunk[:1] == b"\n":
            start = 1
    for m in _LINE_END.finditer(chunk, start):
        _append_to_line(chunk[start:m.start()], state)
        _complete_line(state)
        start = m.end()
    if start < len(chunk):
        _append_to_line(chunk[start:], state)
    elif start > 0 and chunk[-1:] == b"\r":
        state["_skip_lf"] = True


def _accumulate_finish(state):
    """Flush a final line/event the upstream did not terminate."""
    _ensure_state(state)
    if state["_line_len"]:
        _complete_line(state)
    _end_event(state)


def _stream_result(state):
    """(finish_reason, completion_tokens, incomplete, why, emitted_chars) for a scored stream.

    If an event overflowed the buffer, content length is unobservable and is reported as None so
    no incompleteness is invented.
    """
    chars = None if state.get("overflow") else state["chars"]
    fr_, ct_, inc_, why_ = _mark(state["finish_reason"], state["completion_tokens"],
                                 chars, state["tool_calls"])
    return fr_, ct_, inc_, why_, chars


import alloc as _alloc

# Optional: when set, a payload the upstream REJECTS (4xx/5xx) is written here verbatim so the
# rejected request can be inspected offline. Off by default; this is diagnostic, not a log of
# normal traffic. Needed because "Failed to tokenize prompt" is otherwise undebuggable.
DUMP_ON_FAIL = os.environ.get("QG_DUMP_ON_FAIL") or None
MAX_BODY_BYTES = int(os.environ.get("QG_MAX_BODY_BYTES", str(64 * 1024 * 1024)))

# Literal special-token strings that must never travel as ordinary text. llama.cpp renders the
# chat template and then tokenises; a string like "<|image_pad|>" appearing inside a TOOL RESULT
# is tokenised as a real image-pad marker, so the multimodal tokeniser reports image tokens with
# zero bitmaps and rejects the whole request with "Failed to tokenize prompt".
#
# This is not hypothetical: a worker asked to read /props received the entire chat_template as
# tool output, and the next request died with HTTP 400 exactly this way (payload captured in
# /tmp/qg_fail.json, 98,354 bytes, 2026-12-07).
SPECIAL_TOKEN_RE = _re.compile(r"<\|([A-Za-z0-9_]+)\|>")

# Hermes replaces inline tool media with placeholders of the form <__media_<hash>__>. llama.cpp's
# multimodal tokeniser treats that exact shape as a MEDIA MARKER, so a placeholder arriving inside
# a tool result makes the server report "image tokens: N, bitmaps: 0" and reject the whole request
# with "Failed to tokenize prompt" - even though no image was ever sent.
#
# This was the actual cause of the worker 400s: the worker read /props, whose chat_template text
# contained these placeholders, and every subsequent turn in that conversation was rejected.
MEDIA_MARKER_RE = _re.compile(r"<__media_([A-Za-z0-9]+)__>")


def sanitise_special_tokens(body):
    """Escape special-token strings in message CONTENT (never in the system prompt or tools).

    Tool output is data, not instruction: it must not be able to inject control tokens into the
    template. Escaping `<|x|>` to `<\\|x\\|>` keeps the text visibly intact and legible to the
    model while making it impossible for the tokeniser to treat it as a control token.
    Returns (body, n_escaped).
    """
    n = 0

    def fix(t):
        nonlocal n
        if not isinstance(t, str):
            return t
        new, k = SPECIAL_TOKEN_RE.subn(lambda m: "<\\|" + m.group(1) + "\\|>", t)
        n += k
        new, k2 = MEDIA_MARKER_RE.subn(lambda m: "(media:" + m.group(1) + ")", new)
        n += k2
        return new

    msgs = body.get("messages")
    if isinstance(msgs, list):
        for m in msgs:
            if not isinstance(m, dict) or m.get("role") == "system":
                continue
            c = m.get("content")
            if isinstance(c, str):
                m["content"] = fix(c)
            elif isinstance(c, list):
                for part in c:
                    if isinstance(part, dict) and isinstance(part.get("text"), str):
                        part["text"] = fix(part["text"])
    return body, n


def _serialise(body):
    """The one serialisation used for every forwarded chat-completions body."""
    return json.dumps(body).encode()


def _dump_failed(body_bytes, code):
    if not DUMP_ON_FAIL:
        return
    try:
        with open(DUMP_ON_FAIL, "wb") as f:
            f.write(body_bytes)
        with open(DUMP_ON_FAIL + ".meta", "w") as f:
            f.write(f"http_status={code}\nbytes={len(body_bytes)}\n")
    except Exception:
        pass


def payload_shape(body):
    """Compact description of a chat-completions payload, enough to diagnose
    tokeniser/template rejections without storing prompt text.

    Records role sequence, content-part types, image-part count, total text
    length, tool count and the client's requested max_tokens.
    """
    msgs = body.get("messages") or []
    roles, parts = [], {}
    n_image = 0
    text_chars = 0
    n_lists = 0
    for m in msgs:
        if not isinstance(m, dict):
            continue
        roles.append(m.get("role"))
        c = m.get("content")
        if isinstance(c, list):
            n_lists += 1
            for p in c:
                if isinstance(p, dict):
                    t = p.get("type") or "unknown"
                    parts[t] = parts.get(t, 0) + 1
                    if t in ("image_url", "image", "input_image"):
                        n_image += 1
                    if isinstance(p.get("text"), str):
                        text_chars += len(p["text"])
                else:
                    parts["raw"] = parts.get("raw", 0) + 1
        elif isinstance(c, str):
            text_chars += len(c)
    return {"roles": roles, "content_parts": parts, "n_content_lists": n_lists,
            "n_image_parts": n_image, "text_chars": text_chars,
            "n_tools": len(body.get("tools") or []),
            "max_tokens_in": body.get("max_tokens")}


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code, payload):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _forward(self, body_bytes, streaming):
        """Proxy upstream. Returns (finish_reason, completion_tokens, incomplete)."""
        req = urllib.request.Request(UPSTREAM + self.path, data=body_bytes,
                                     method="POST")
        req.add_header("Content-Type", "application/json")
        try:
            return self._forward_inner(req, streaming)
        except urllib.error.HTTPError as e:
            _dump_failed(body_bytes, e.code)
            raise

    def _forward_inner(self, req, streaming):
        with urllib.request.urlopen(req, timeout=3600) as r:
            ct = r.headers.get("Content-Type", "application/json")
            # Non-streaming responses are inspected BEFORE the status line goes out, so a turn the
            # guard has judged truncated is no longer reported as an unqualified 200. Streaming
            # cannot do this - headers must precede the first byte - so for streams the verdict is
            # recorded server-side and in metrics only. That asymmetry is deliberate and documented.
            if streaming or "event-stream" in ct:
                self.send_response(r.status)
                self.send_header("Content-Type", ct)
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                state = _new_stream_state()
                while True:
                    chunk = r.read1(65536) if hasattr(r, "read1") else r.read(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()
                    _accumulate(chunk, state)
                _accumulate_finish(state)
                return _stream_result(state)
            data = r.read()
            try:
                res = _scan_json(json.loads(data))
            except Exception:
                res = (None, None, None, None, None)
            self.send_response(r.status)
            self.send_header("Content-Type", ct)
            # Carry the verdict on the response. Status and body are unchanged so clients keep
            # working, but a monitor or test can now see a truncated turn without reading our log
            # and without trusting it.
            _fr, _ct, _inc, _why, _n = res
            # Three states, not two. An unknown verdict (unparseable body, empty body, no choices)
            # must NEVER be presented as "false", because that would tell the client a response was
            # verified complete when it was not inspected at all. Absence of evidence is not evidence
            # of completeness - that is the whole failure class this guard exists to prevent.
            if _inc is None:
                _flag = "unknown"
            elif _inc:
                _flag = str(_why or "incomplete")
            else:
                _flag = "false"
            self.send_header("X-QG-Incomplete", _flag)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return res

    def _finish(self, action, base, res=None, fin=None):
        fr, ct, incomplete, why, chars = fin if fin else (None, None, None, None, None)
        rec = {**base, "action": action, "finish_reason": fr,
               "completion_tokens": ct, "incomplete": incomplete,
               "incomplete_reason": why,
               # Streaming responses omit usage unless the client asks for it, so
               # completion_tokens can legitimately be None. Emitted character count is
               # always available and is recorded rather than inventing a token number.
               "emitted_chars": chars}
        if res:
            rec.update({"reasoning_budget": res.get("reasoning_budget"),
                        "max_tokens": res.get("max_tokens"),
                        "answer_space": res.get("answer_space"),
                        "detail": res.get("detail")})
        log_record(rec)

    def handle_one_request(self):
        """Absorb client disconnects. A reset mid-request is normal client behaviour
        (health probe, cancelled turn), not a server fault - do not dump a traceback."""
        try:
            super().handle_one_request()
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            self.close_connection = True

    def do_GET(self):
        try:
            with urllib.request.urlopen(UPSTREAM + self.path, timeout=60) as r:
                data = r.read()
                self.send_response(r.status)
                self.send_header("Content-Type", r.headers.get("Content-Type", "application/json"))
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        except urllib.error.HTTPError as e:
            data = e.read()
            self.send_response(e.code)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as e:
            self._send(502, {"error": f"upstream unavailable: {e}"})

    def do_POST(self):
        # Parse defensively: a malformed or hostile Content-Length must not raise into the
        # request path, and an unbounded value must not be read into memory. 64 MiB is far
        # above any legitimate 262k-token prompt (those arrive as ~1-4 MiB of JSON).
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            self._send(411, {"error": {"type": "bad_request",
                                      "message": "invalid Content-Length"}})
            return
        if n < 0:
            self._send(411, {"error": {"type": "bad_request",
                                      "message": "negative Content-Length"}})
            return
        if n > MAX_BODY_BYTES:
            self._send(413, {"error": {"type": "payload_too_large",
                                      "message": f"request body {n} exceeds {MAX_BODY_BYTES}"}})
            return
        raw = self.rfile.read(n) if n else b""
        if "/chat/completions" not in self.path or "/input_tokens" in self.path:
            self._safe_forward(raw, False); return
        try:
            body = json.loads(raw)
        except Exception:
            body = None
        if not isinstance(body, dict):
            self._safe_forward(raw, False); return

        body, n_escaped = sanitise_special_tokens(body)

        streaming = bool(body.get("stream"))
        requested = body.get("reasoning_budget_tokens")
        base = {"ts": time.time(), "port": LISTEN_PORT,
                "requested_reasoning": requested,
                "has_tools": bool(body.get("tools")), "stream": streaming,
                "model": body.get("model"),
                "special_tokens_escaped": n_escaped,
                **payload_shape(body)}

        ctx = _ctx_size()
        prompt_tokens, why = count_prompt_tokens(body)
        if prompt_tokens is None:
            # Counting unavailable: do not block inference, but record loudly. Forward the
            # SANITISED body, never `raw`: the original bytes still carry <|image_pad|> and
            # media markers and would reproduce the upstream 400 on exactly this path.
            base["count_failed"] = why
            fin = self._safe_forward(_serialise(body), streaming)
            self._finish("passthrough_no_count", base, None, fin)
            return

        base.update({"prompt_tokens": prompt_tokens, "ctx": ctx})
        res = _alloc.allocate(ctx, prompt_tokens, requested, bool(body.get("tools")),
                              reserve_answer=RESERVE_ANSWER, reserve_toolcall=RESERVE_TOOLCALL,
                              min_reasoning=MIN_VIABLE, max_reasoning=MAX_REASONING,
                              max_completion=MAX_COMPLETION,
                              client_max_tokens=body.get("max_tokens"))

        if not res.get("ok"):
            log_record({**base, "action": "reject", "detail": res.get("detail"),
                        "incomplete": None})
            self._send(413, {"error": {"type": "insufficient_context",
                                       "message": res.get("detail"),
                                       "hint": "compact or checkpoint the session before continuing"}})
            return

        body["reasoning_budget_tokens"] = res["reasoning_budget"]
        body["max_tokens"] = res["max_tokens"]
        fin = self._safe_forward(_serialise(body), streaming)
        self._finish(res["action"], base, res, fin)

    def _safe_forward(self, body_bytes, streaming):
        try:
            return self._forward(body_bytes, streaming)
        except urllib.error.HTTPError as e:
            d = e.read(); self.send_response(e.code)
            self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d)
            return None, None, None, None, None
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            return None, None, None, None, None
        except Exception as e:
            try:
                self._send(502, {"error": {"type": "upstream_failure", "message": str(e)}})
            except Exception:
                pass
            return None, None, None, None, None


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    ctx = _ctx_size()
    print(f"qwenguard :{LISTEN_PORT} -> {UPSTREAM} ctx={ctx}", flush=True)
    with Server(("127.0.0.1", LISTEN_PORT), Handler) as srv:
        srv.serve_forever()


if __name__ == "__main__":
    main()
