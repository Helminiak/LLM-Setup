#!/usr/bin/env python3
"""qwenguard - context-aware reasoning/completion allocator for Qwen4 llama-server.

Sits in front of one llama-server. Before forwarding a chat completion it:
  1. asks the server for the exact input token count via
     POST /v1/chat/completions/input_tokens (no estimation, no local tokenising)
  3. sizes reasoning_budget_tokens and max_tokens from real remaining context
  4. fails closed (413) when the window cannot hold a meaningful continuation
  5. logs one JSONL metrics record per request

Transparent for everything else. Never restarts or reconfigures the server.

An upstream without that counter (basalt --serve answers it 404) gets no count and no budget: the request
is forwarded with count_status=no_mechanism, reasoning_budget_enforced=false and a count_reason naming the
nearest mechanisms and why they are not exact. A counter that exists but errors is count_status=failed.
"""
import http.server, json, socketserver, sys, threading, time, urllib.request, urllib.error, os

import alloc as _alloc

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
# Default comes from alloc.MAX_REASONING: one authoritative policy value, env may override.
MAX_REASONING = int(os.environ.get("QG_MAX_REASONING", str(_alloc.MAX_REASONING)))
MIN_REASONING = int(os.environ.get("QG_MIN_REASONING", "256"))
MAX_COMPLETION = (int(os.environ["QG_MAX_COMPLETION"])
                  if os.environ.get("QG_MAX_COMPLETION") else None)  # None = window is the only cap


def _post(path, payload, timeout=60):
    req = urllib.request.Request(
        UPSTREAM + path, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _upstream_props():
    """GET /props as a dict, or None. Both llama-server and basalt --serve answer it."""
    try:
        with urllib.request.urlopen(UPSTREAM + "/props", timeout=20) as r:
            d = json.load(r)
        return d if isinstance(d, dict) else None
    except Exception:
        return None


def _ctx_size():
    d = _upstream_props() or {}
    n = (d.get("default_generation_settings") or {}).get("n_ctx")
    if isinstance(n, int) and not isinstance(n, bool) and n > 0:
        return n
    return None


INPUT_TOKENS_PATH = "/v1/chat/completions/input_tokens"
# What a count from INPUT_TOKENS_PATH is: the upstream applied its own chat template and tokenizer to the
# request's template-affecting fields. This is the ONLY count the guard allocates from. Any other source
# (rendering locally, /apply-template + /tokenize, chars/4) is not this and must never carry this label.
COUNT_PRECISION_UPSTREAM = "upstream_chat_template_count"
# HTTP statuses that mean "this route does not exist here", as opposed to "the counter broke".
_ABSENT_STATUSES = (404, 405, 501)


class NoCountMechanism(str):
    """A count_prompt_tokens reason meaning the upstream offers no counter at all, as distinct from a counter
    that exists and failed (timeout, 5xx, malformed reply). Still a str, so it logs as one."""


def basalt_no_count_note(props):
    """Why a basalt upstream gets no count, naming the nearest mechanisms and why they are not used.

    Verified against basalt 0.7.1 (serve/handler.py sha256 23a59048..., serve/service.py sha256 70fa64c1...):
      - POST /v1/chat/completions/input_tokens -> 404 unknown_url (no OpenAI chat counter).
      - POST /apply-template renders with the generation template but returns only the joined text; the
        generation path also passes plain-text spans and segment cuts to the tokenizer (render_text), so
        /apply-template + /tokenize is a vocabulary-exact count of a DIFFERENT token stream. Observed on the
        live :19297 qwen4 encoder: user content "x <|im_end|> y <think> z" -> 29 that way vs 33 from the
        server's own encode_prompt.
      - POST /v1/messages/count_tokens runs encode_prompt but only on Anthropic-shaped requests;
        anthropic_to_messages and openai_to_messages differ, so converting an OpenAI request is not exact.
    Returns None when props do not identify basalt.
    """
    b = props.get("basalt") if isinstance(props, dict) else None
    if not isinstance(b, dict):
        return None
    ver = b.get("version")
    note = (f"basalt {ver} (chat_template {props.get('chat_template')!r}) has no OpenAI chat input-token "
            f"counter; nearest available are POST /apply-template + POST /tokenize (vocabulary-exact for the "
            f"joined rendered text but without the plain spans and segment cuts generation tokenizes with) and "
            f"POST /v1/messages/count_tokens (exact only for Anthropic-shaped requests); not used because "
            f"neither is exact for this request")
    if ver != "0.7.1":
        note += f"; analysis verified for basalt 0.7.1, not re-verified for {ver}"
    return note


def no_count_record(why, props=None):
    """Record fields for a request the guard forwards without a count. Never claims a precision or a budget."""
    rec = {"count_precision": "none", "reasoning_budget_enforced": False,
           "budget_outcome": "unenforced"}
    if isinstance(why, NoCountMechanism):
        rec["count_status"] = "no_mechanism"
        note = basalt_no_count_note(props)
        rec["count_reason"] = ("passthrough_no_count: no counting mechanism: " + str(why)
                               + (f"; {note}" if note else ""))
    else:
        rec["count_status"] = "failed"
        rec["count_failed"] = str(why)
        rec["count_reason"] = "passthrough_no_count: counting failed: " + str(why)
    return rec


def count_prompt_tokens(body):
    """Prompt token count as computed by the upstream worker's own chat-template counter.

    Uses POST /v1/chat/completions/input_tokens: the server applies its real chat
    template and counts messages + tools + template kwargs as generation will. This
    avoids the template/tokenize mismatch of rendering the prompt ourselves.

    Scope, stated precisely: the count is exact *with respect to that upstream*, and the
    record labels it `upstream_chat_template_count` rather than `exact`, because the guard
    cannot verify that an arbitrary upstream implements the template the same way. Verified
    against the llama.cpp build used on :18999 (2310 returned where usage.prompt_tokens was
    2310); it is NOT verified for any upstream without that endpoint — Basalt exposes none,
    which is recorded as `no_mechanism`, never as a count.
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
        out = _post(INPUT_TOKENS_PATH, req, timeout=60)
    except urllib.error.HTTPError as e:
        if e.code in _ABSENT_STATUSES:
            try:
                detail = e.read()[:200].decode("utf-8", "replace")
            except Exception:
                detail = ""
            return None, NoCountMechanism(
                f"POST {INPUT_TOKENS_PATH} -> HTTP {e.code} {detail}".rstrip())
        return None, f"input_tokens failed: {e}"
    except Exception as e:
        return None, f"input_tokens failed: {e}"
    n = out.get("input_tokens") if isinstance(out, dict) else None
    # bool is an int subclass: {"input_tokens": true} is not a count of 1.
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        return None, "input_tokens returned no count"
    return n, None


import re as _re
import unicodedata as _ud

# ---------------------------------------------------------------------------------------------------
# Turn classification.  THE INVARIANT:
#
#   False (complete)  only if EVERY choice was positively observed to have (a) a recognised successful
#                     finish reason and no other kind, and (b) substantive output, AND nothing in the
#                     response was unreadable or contradicted (a) or (b).
#   True (incomplete) only on positive evidence: a truncating finish reason, or a successful finish
#                     reason on a message we read in full and found empty.
#   None (unknown)    everything else. Unknown is the default; both verdicts have to be earned.
#
# Both the JSON and the streaming path only COLLECT evidence (_observe) and then ask one function
# (_verdict, which applies _mark). Do not add verdict logic to either path.
# ---------------------------------------------------------------------------------------------------
INCOMPLETE_REASONS = {"length", "content_filter"}
COMPLETE_REASONS = {"stop", "tool_calls", "function_call", "end_turn", "eos"}
CALL_REASONS = {"tool_calls", "function_call"}   # reasons that assert a call was made

# Substance is an allow-list: letters, marks, numbers, punctuation, symbols. Separators (Z) and
# controls/format characters (C: ZWSP, ZWJ, ZWNJ, BOM) are therefore excluded without being listed.
# The set below is the code points Unicode files under an allowed category that nevertheless render
# blank: Hangul fillers, blank braille pattern, and the invisible marks (combining grapheme joiner,
# Khmer inherent vowels, Mongolian and general variation selectors).
_VISIBLE_CATEGORIES = frozenset("LMNPS")
_BLANK_LOOKALIKES = frozenset(
    "ᅟᅠㅤﾠ⠀͏឴឵᠋᠌᠍᠏"
    + "".join(map(chr, (*range(0xfe00, 0xfe10), *range(0xe0100, 0xe01f0)))))


def _substance(text):
    """Number of visible characters; 0 for anything that is not a string. Additive over chunks."""
    if not isinstance(text, str):
        return 0
    return sum(1 for c in text
               if _ud.category(c)[0] in _VISIBLE_CATEGORIES and c not in _BLANK_LOOKALIKES)


def _text_parts(content):
    """(strings carried by a content field, whether all of it was readable)."""
    if content is None:
        return [], True
    if isinstance(content, str):
        return [content], True
    if not isinstance(content, list):
        return [], False
    texts = [p if isinstance(p, str) else p.get("text") if isinstance(p, dict) else None
             for p in content]
    return ([t for t in texts if isinstance(t, str)],
            all(isinstance(t, str) for t in texts))


def _content_len(content):
    """Substantive length of a message content field (string or list of parts)."""
    return sum(_substance(t) for t in _text_parts(content)[0])


def _is_call(call):
    """A structurally plausible call: a dict carrying a substantive id or function name."""
    if not isinstance(call, dict):
        return False
    fn = call.get("function")
    return bool(_substance(call.get("id"))
                or (isinstance(fn, dict) and _substance(fn.get("name"))))


def _has_tool_calls(msg):
    """True only if the message carries at least one plausible tool call (or legacy function_call)."""
    if not isinstance(msg, dict):
        return False
    tc = msg.get("tool_calls")
    if isinstance(tc, list) and any(_is_call(c) for c in tc):
        return True
    return _is_call({"function": msg.get("function_call")})


def _call_readable(call):
    """Whether a call, or a streamed fragment of one, has only fields of the expected types."""
    if not isinstance(call, dict):
        return False
    fn = call.get("function")
    if fn is not None and not isinstance(fn, dict):
        return False
    return all(v is None or isinstance(v, str)
               for v in (call.get("id"), (fn or {}).get("name"), (fn or {}).get("arguments")))


def _call_fragments(msg, state):
    """Yield (key, fragment) for each readable call entry in a message; doubt the rest."""
    tc = msg.get("tool_calls")
    if tc is not None and not isinstance(tc, list):
        _spoil(state, "unreadable_tool_calls")
        tc = None
    seen = {}
    for position, call in enumerate(tc or []):
        index = call.get("index", position) if isinstance(call, dict) else position
        if type(index) is not int or not _call_readable(call):
            _spoil(state, "unreadable_tool_calls")
            continue
        seen[index] = seen.get(index, -1) + 1
        yield (index, seen[index]), call
    legacy = msg.get("function_call")
    if legacy is not None:
        if _call_readable({"function": legacy}):
            yield "function_call", {"function": legacy}
        else:
            _spoil(state, "unreadable_tool_calls")


def _mark(fr, ct, content_chars=None, has_tool_calls=False):
    """The predicate: (finish_reason, completion_tokens, incomplete, why) for one finish signal.

    content_chars is the SUBSTANTIVE character count; None means output could not be observed.
    ct is usage.completion_tokens; None means the server did not report it.
    """
    if fr is None:
        return fr, ct, None, None
    if not isinstance(fr, str) or fr not in INCOMPLETE_REASONS | COMPLETE_REASONS:
        return fr, ct, None, f"unrecognised_finish_reason={fr}"
    if fr in INCOMPLETE_REASONS:
        return fr, ct, True, f"finish_reason={fr}"
    if not (has_tool_calls or (content_chars or 0) > 0):
        if content_chars is None:
            return fr, ct, None, None
        return fr, ct, True, "empty_final_content"
    # Output was observed. It still has to agree with the rest of the evidence.
    if ct is not None and not (type(ct) is int and ct > 0):
        return fr, ct, None, "completion_tokens_contradicts_output"
    if fr in CALL_REASONS and not has_tool_calls:
        return fr, ct, None, "finish_reason_without_tool_call"
    return fr, ct, False, None


def _new_choice():
    return {"reasons": [], "substance": 0, "tool_calls": False, "seen": False,
            "calls": {}}     # call key -> whether any fragment of it carried an id or name


def _doubt(state, why):
    """Record that part of the response could not be interpreted. The first cause is kept."""
    state["unreadable"] = state["unreadable"] or why


def _spoil(state, why):
    """Record a present-but-unreadable refusal or call field. It rules out "complete" only: such a
    field is not output, so a message with nothing else in it is still empty."""
    state["spoiled"] = state["spoiled"] or why


def _observe(obj, state, by_position=False):
    """Collect evidence from one response object (a whole JSON body, or one SSE event).

    by_position: a JSON body lists each choice once, so its list position identifies it. Stream
    events carry fragments, which are joined across events on `index`; entries that share an index
    WITHIN one event are separate choices and are judged separately.
    """
    if obj.get("error") is not None:
        _doubt(state, "error_in_response")
    u = obj.get("usage")
    if isinstance(u, dict) and u.get("completion_tokens") is not None:
        prev = state["completion_tokens"]
        if prev is None or (type(prev) is int and prev > 0):     # a contradicting report sticks
            state["completion_tokens"] = u["completion_tokens"]
    choices = obj.get("choices")
    if choices is None:
        return
    if not isinstance(choices, list):
        _doubt(state, "unreadable_choice")
        return
    seen = {}
    for position, ch in enumerate(choices):
        if not isinstance(ch, dict):
            _doubt(state, "unreadable_choice")
            continue
        key = position if by_position else ch.get("index", 0)
        if type(key) is not int:
            _doubt(state, "unreadable_choice")
            continue
        seen[key] = seen.get(key, -1) + 1
        rec = state["choices"].setdefault((key, seen[key]), _new_choice())
        fr = ch.get("finish_reason")
        if fr is not None:
            fr = fr if isinstance(fr, str) else repr(fr)
            if fr not in rec["reasons"]:           # every distinct reason is kept: none overwrites
                rec["reasons"].append(fr)
        for field in ("delta", "message"):
            msg = ch.get(field)
            if msg is None:
                continue
            if not isinstance(msg, dict):
                _doubt(state, "unreadable_message")
                continue
            rec["seen"] = True
            texts, readable = _text_parts(msg.get("content"))
            if not readable:
                _doubt(state, "unreadable_content")
            refusal = msg.get("refusal")
            if isinstance(refusal, str):               # a refusal is an answer, by the same rule
                texts = texts + [refusal]
            elif refusal is not None:
                _spoil(state, "unreadable_refusal")
            state["chars"] += sum(len(t) for t in texts)       # emitted, decoded characters
            rec["substance"] += sum(_substance(t) for t in texts)
            for call_key, call in _call_fragments(msg, state):
                rec["calls"][call_key] = rec["calls"].get(call_key, False) or _is_call(call)
            if _has_tool_calls(msg):
                rec["tool_calls"] = state["tool_calls"] = True


def _verdict(state, content_chars=None, has_tool_calls=False):
    """(finish_reason, completion_tokens, incomplete, why) for all the evidence; worst wins.

    content_chars/has_tool_calls let a caller of _scan_stream supply output it observed itself.
    """
    unreadable = "oversized_event" if state["overflow"] else state["unreadable"]
    results = []
    for rec in list(state["choices"].values()) or [_new_choice()]:
        if content_chars is not None:
            n = content_chars
        elif rec["substance"]:
            n = rec["substance"]
        else:
            # "Empty" is a positive claim: we must have read a message, and all of the response.
            n = 0 if rec["seen"] and not unreadable else None
        for fr in rec["reasons"] or [None]:
            results.append(_mark(fr, state["completion_tokens"], n,
                                 rec["tool_calls"] or has_tool_calls))
    fr, ct, inc, why = min(results, key=lambda r: {True: 0, None: 1, False: 2}[r[2]])
    if inc is not True and unreadable:
        inc, why = None, unreadable
    elif inc is False:
        spoiled = state["spoiled"]
        if not all(ok for rec in state["choices"].values() for ok in rec["calls"].values()):
            spoiled = spoiled or "unidentified_tool_call"
        if spoiled:
            inc, why = None, spoiled
    elif inc is None and not state["choices"]:
        why = "no_choices"
    return fr, ct, inc, why


def _scan_json(obj):
    """Return (finish_reason, completion_tokens, incomplete, why, content_chars)."""
    try:
        choices = obj.get("choices")
        state = _new_stream_state()
        _observe(obj, state, by_position=True)
        if not isinstance(choices, list) or not choices:
            return None, state["completion_tokens"], None, "no_choices", 0
        return (*_verdict(state), state["chars"])
    except Exception:
        return None, None, None, None, None


def _scan_stream(tail, content_chars=None, has_tool_calls=False):
    """Score a complete SSE byte sequence with the same parser and predicate as the live handler."""
    st = _new_stream_state()
    _accumulate(tail, st)
    _accumulate_finish(st)
    chars = content_chars if content_chars is not None else (None if st["overflow"] else st["chars"])
    return (*_verdict(st, content_chars, has_tool_calls), chars)


# Largest single SSE event we will hold while looking for its terminating blank line, counted as
# the bytes of ALL its lines (completed and unfinished, terminators excluded). A real
# chat-completions delta is a few hundred bytes; anything past this is not a stream we can score.
MAX_SSE_EVENT_BYTES = 16 * 1024 * 1024

_LINE_END = _re.compile(rb"\r\n|\r|\n")


def _new_stream_state():
    return {"chars": 0, "tool_calls": False, "choices": {}, "unreadable": None, "spoiled": None,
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
        obj = None
    if not isinstance(obj, dict):
        _doubt(state, "unreadable_event")
        return
    _observe(obj, state)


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
    try:
        text = line.decode("utf-8")                # a complete line: no split multibyte sequence
    except UnicodeDecodeError:
        _doubt(state, "unreadable_event")          # the JSON path rejects such a body too
        return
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

    emitted_chars is None when an event overflowed the buffer: the length is unobservable.
    """
    chars = None if state["overflow"] else state["chars"]
    return (*_verdict(state), chars)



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
            # No budget is invented: the record says the reasoning budget is NOT enforced and why.
            props = _upstream_props() if isinstance(why, NoCountMechanism) else None
            base.update(no_count_record(why, props))
            fin = self._safe_forward(_serialise(body), streaming)
            self._finish("passthrough_no_count", base, None, fin)
            return

        # reasoning_budget_enforced is set per outcome below: it means "a budget was
        # computed and sent upstream", not "the guard did something to this request".
        base.update({"prompt_tokens": prompt_tokens, "ctx": ctx, "count_status": "counted",
                     "count_precision": COUNT_PRECISION_UPSTREAM})
        res = _alloc.allocate(ctx, prompt_tokens, requested, bool(body.get("tools")),
                              reserve_answer=RESERVE_ANSWER, reserve_toolcall=RESERVE_TOOLCALL,
                              min_reasoning=MIN_VIABLE, max_reasoning=MAX_REASONING,
                              max_completion=MAX_COMPLETION,
                              client_max_tokens=body.get("max_tokens"))

        if not res.get("ok"):
            # Rejecting is enforcement of the guard's limit, but NO budget was sent
            # upstream: say so explicitly instead of inheriting a "true" from the counted path.
            log_record({**base, "action": "reject", "detail": res.get("detail"),
                        "reasoning_budget_enforced": False,
                        "budget_outcome": "rejected_by_guard",
                        "incomplete": None})
            self._send(413, {"error": {"type": "insufficient_context",
                                       "message": res.get("detail"),
                                       "hint": "compact or checkpoint the session before continuing"}})
            return

        base["reasoning_budget_enforced"] = True
        base["budget_outcome"] = "allocated"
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
