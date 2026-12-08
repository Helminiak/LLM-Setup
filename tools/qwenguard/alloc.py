"""Context-aware reasoning/completion allocation for Qwen4 llama-server.

CRITICAL SEMANTIC (verified empirically): `max_tokens` is a cap on TOTAL
generation, thinking included. Probe: max_tokens=2048 on a hard task returned
finish=length with completion_tokens=2048 and empty content - the whole budget
went to thinking. So reasoning must be carved OUT of max_tokens, never added to it.

Correct invariant: reasoning + (answer + tool reserve) <= max_tokens <= remaining.
"""

RESERVE_ANSWER = 8192
RESERVE_TOOLCALL = 1024
MIN_REASONING = 256
MAX_REASONING = 24576  # policy default for UNBUDGETED requests; an explicit client budget
                       # is honoured up to the window ceiling instead of being capped here
MAX_COMPLETION = None  # None = do not impose a cap beyond the remaining window
MIN_ANSWER = 512       # refuse to return an allocation that cannot emit a usable reply


def allocate(ctx, prompt_tokens, requested_reasoning, has_tools,
             reserve_answer=None, reserve_toolcall=None, min_reasoning=None,
             max_reasoning=None, max_completion=None, client_max_tokens=None,
             min_answer=None):
    """Size reasoning and total-generation budget from real remaining context.

    Returns {ok, reasoning_budget, max_tokens, answer_space, action, detail}.
    Fails closed when the window cannot hold both the reasoning and the reserve.
    """
    reserve_answer = RESERVE_ANSWER if reserve_answer is None else reserve_answer
    reserve_toolcall = RESERVE_TOOLCALL if reserve_toolcall is None else reserve_toolcall
    min_reasoning = MIN_REASONING if min_reasoning is None else min_reasoning
    max_reasoning = MAX_REASONING if max_reasoning is None else max_reasoning
    min_answer = MIN_ANSWER if min_answer is None else min_answer
    if not isinstance(ctx, int) or ctx <= 0:
        return {"ok": False, "detail": "unknown context size"}
    if not isinstance(prompt_tokens, int) or prompt_tokens < 0:
        return {"ok": False, "detail": f"invalid prompt token count {prompt_tokens!r}"}

    reserve = reserve_answer + (reserve_toolcall if has_tools else 0)
    remaining = ctx - prompt_tokens
    if remaining <= 0:
        return {"ok": False, "detail": (
            f"prompt already fills the context: ctx={ctx} prompt={prompt_tokens}")}

    # Default: no cap beyond the window itself. Observed live completions reach 42,244
    # tokens, so any fixed ceiling below that would truncate work that currently succeeds.
    window_cap = remaining if max_completion is None else min(max_completion, remaining)

    # A supplied client budget must be honoured exactly: never raised, never silently
    # treated as absent. Zero/negative/invalid values are a caller error, not "no cap".
    if client_max_tokens is not None:
        if not isinstance(client_max_tokens, int) or isinstance(client_max_tokens, bool) \
                or client_max_tokens <= 0:
            return {"ok": False, "detail": f"invalid client max_tokens {client_max_tokens!r}"}

    # Same rule for a declared reasoning budget: absent (None) means "use the policy default";
    # anything else must be a positive int. 0, negatives, True/False, floats and strings used
    # to fall through to the UNBUDGETED branch and receive MAX_REASONING - a caller asking for
    # zero thinking silently got the maximum. Reject them, as client_max_tokens is rejected.
    if requested_reasoning is not None:
        if not isinstance(requested_reasoning, int) or isinstance(requested_reasoning, bool) \
                or requested_reasoning <= 0:
            return {"ok": False,
                    "detail": f"invalid client reasoning budget {requested_reasoning!r}"}

    max_tokens = window_cap if client_max_tokens is None else min(window_cap, client_max_tokens)

    # The answer reserve protects the reply from being starved by thinking. It is a
    # PREFERENCE, not a hard floor: it is always capped by what the effective budget can
    # actually hold alongside the minimum reasoning. Applying it strictly whenever no client
    # cap was supplied made the verdict depend on whether a client cap was present
    # (1,024 remaining failed without a cap but passed with cap=1024) - flagged twice in
    # independent review. One uniform rule removes the asymmetry, and MIN_ANSWER below is the
    # single condition under which a turn is refused.
    reserve = min(reserve, max(0, max_tokens - min_reasoning))

    reasoning_ceiling = max_tokens - reserve
    if reasoning_ceiling < min_reasoning:
        return {"ok": False, "detail": (
            f"insufficient context: ctx={ctx} prompt={prompt_tokens} remaining={remaining} "
            f"max_tokens={max_tokens} reserve={reserve} "
            f"reasoning_ceiling={reasoning_ceiling} min_reasoning={min_reasoning}")}

    # An explicit client budget is authoritative up to what the window can actually hold.
    # A fixed policy ceiling must not silently cap a budget the caller declared: doing so
    # makes "no artificial reasoning cap" false for every request that names its own budget
    # (owner directive 2026-12-07: completion 16384-24576 or higher when context permits).
    # The window ceiling remains the hard limit; MIN_REASONING is the floor.
    if requested_reasoning is not None:      # validated above: a positive int
        want = requested_reasoning
        cap = reasoning_ceiling
    else:
        want = max_reasoning
        cap = min(max_reasoning, reasoning_ceiling)
    reasoning = max(min_reasoning, min(want, cap))
    answer_space = max_tokens - reasoning
    # A "successful" allocation with no room for a reply is a failure, not a pass: the caller
    # would receive finish_reason=length with empty content. Codex review finding, 2026-12-07.
    if answer_space < min_answer:
        return {"ok": False, "detail": (
            f"no answer space: ctx={ctx} prompt={prompt_tokens} max_tokens={max_tokens} "
            f"reasoning={reasoning} answer_space={answer_space} min_answer={min_answer}")}

    return {"ok": True,
            "reasoning_budget": reasoning,
            "max_tokens": max_tokens,
            "answer_space": answer_space,
            "action": "pass" if reasoning == want else "clamp",
            "detail": (f"ctx={ctx} prompt={prompt_tokens} remaining={remaining} "
                       f"reasoning={reasoning} max_tokens={max_tokens} "
                       f"answer_space={answer_space} reserve={reserve}")}
