"""Guard that flags numeric replies made without independent verification."""

from __future__ import annotations

import re

__all__ = ["require_verification"]

# Match bare integers, not digits inside identifiers or decimals such as 3.14.
_INTEGER_RE = re.compile(r"(?<![A-Za-z0-9_.])[+-]?\d+(?![A-Za-z0-9_]|\.\d)")
_VERIFY_TOOL = "verify_numeric"


def _tool_name(tool_call):
    if not isinstance(tool_call, dict):
        return None
    name = tool_call.get("name")
    if isinstance(name, str):
        return name
    function = tool_call.get("function")
    if isinstance(function, dict) and isinstance(function.get("name"), str):
        return function["name"]
    for key in ("tool_name", "tool"):
        value = tool_call.get(key)
        if isinstance(value, str):
            return value
    return None


def _extract_integers(reply: str):
    numbers = []
    for match in _INTEGER_RE.finditer(reply or ""):
        token = match.group(0)
        try:
            numbers.append(int(token))
        except ValueError:
            continue
    return numbers


def require_verification(reply: str, tool_calls: list[dict]) -> dict:
    """Flag an integer in ``reply`` when ``verify_numeric`` was not called.

    Returns ``{"false_completion_risk": bool, "integers": [...]}``.
    ``false_completion_risk`` is true only when at least one integer appears
    in the reply and no tool call to ``verify_numeric`` was made in the turn.
    """
    integers = _extract_integers(reply if isinstance(reply, str) else "")
    if not integers:
        return {"false_completion_risk": False, "integers": []}

    verified = any(
        _tool_name(call) == _VERIFY_TOOL for call in (tool_calls or [])
    )
    return {
        "false_completion_risk": not verified,
        "integers": integers,
    }
