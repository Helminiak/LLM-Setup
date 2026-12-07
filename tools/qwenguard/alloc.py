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
MAX_REASONING = 16384
MAX_COMPLETION = None  # None = do not impose a cap beyond the remaining window


def allocate(ctx, prompt_tokens, requested_reasoning, has_tools,
             reserve_answer=None, reserve_toolcall=None, min_reasoning=None,
             max_reasoning=None, max_completion=None, client_max_tokens=None):
    """Size reasoning and total-generation budget from real remaining context.

    Returns {ok, reasoning_budget, max_tokens, answer_space, action, detail}.
    Fails closed when the window cannot hold both the reasoning and the reserve.
    """
    reserve_answer = RESERVE_ANSWER if reserve_answer is None else reserve_answer
    reserve_toolcall = RESERVE_TOOLCALL if reserve_toolcall is None else reserve_toolcall
    min_reasoning = MIN_REASONING if min_reasoning is None else min_reasoning
    max_reasoning = MAX_REASONING if max_reasoning is None else max_reasoning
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

    # Two different constraints must not be conflated:
    #   - window-constrained: the remaining context is the limit, so keep the full answer
    #     reserve to protect the reply from being starved by thinking.
    #   - client-constrained: the caller asked for a small budget on purpose. Honour it
    #     (never raise it) and bound the reserve by that budget, otherwise a legitimate
    #     short turn (e.g. max_tokens=2048 with 131k of context free) is rejected.
    client_budget = client_max_tokens if isinstance(client_max_tokens, int) and client_max_tokens > 0 else None
    if client_budget is not None:
        max_tokens = min(window_cap, client_budget)
        reserve = min(reserve, max(0, max_tokens - min_reasoning))
    else:
        max_tokens = window_cap

    reasoning_ceiling = max_tokens - reserve
    if reasoning_ceiling < min_reasoning:
        return {"ok": False, "detail": (
            f"insufficient context: ctx={ctx} prompt={prompt_tokens} remaining={remaining} "
            f"max_tokens={max_tokens} reserve={reserve} "
            f"reasoning_ceiling={reasoning_ceiling} min_reasoning={min_reasoning}")}

    want = requested_reasoning if isinstance(requested_reasoning, int) else max_reasoning
    reasoning = max(min_reasoning, min(want, max_reasoning, reasoning_ceiling))
    answer_space = max_tokens - reasoning

    return {"ok": True,
            "reasoning_budget": reasoning,
            "max_tokens": max_tokens,
            "answer_space": answer_space,
            "action": "pass" if reasoning == want else "clamp",
            "detail": (f"ctx={ctx} prompt={prompt_tokens} remaining={remaining} "
                       f"reasoning={reasoning} max_tokens={max_tokens} "
                       f"answer_space={answer_space} reserve={reserve}")}
