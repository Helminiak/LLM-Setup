"""Deterministic arithmetic verification for model-proposed numeric answers.

The model may only propose a number.  This module recomputes the number from a
restricted arithmetic expression using the standard-library ``ast`` module and
never calls ``eval``/``exec``.
"""

from __future__ import annotations

import ast
import re
from fractions import Fraction

__all__ = ["verify"]

_CLAIM_RE = re.compile(r"^[+-]?\d+$")
_MAX_EXPONENT = 1000

_ALLOWED_BINOPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow)
_ALLOWED_UNARYOPS = (ast.UAdd, ast.USub)


class _ExpressionRejected(ValueError):
    """Raised when an expression contains a disallowed construct."""


def _check_ast(node: ast.AST) -> None:
    if isinstance(node, ast.Expression):
        _check_ast(node.body)
        return
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, int):
            raise _ExpressionRejected(
                "only integer constants are allowed (got %r)" % (node.value,)
            )
        return
    if isinstance(node, ast.BinOp):
        if not isinstance(node.op, _ALLOWED_BINOPS):
            raise _ExpressionRejected(
                "operator %s is not allowed" % type(node.op).__name__
            )
        _check_ast(node.left)
        _check_ast(node.right)
        return
    if isinstance(node, ast.UnaryOp):
        if not isinstance(node.op, _ALLOWED_UNARYOPS):
            raise _ExpressionRejected(
                "unary operator %s is not allowed" % type(node.op).__name__
            )
        _check_ast(node.operand)
        return
    raise _ExpressionRejected(
        "disallowed syntax: %s" % type(node).__name__
    )


def _eval_node(node: ast.AST):
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.UnaryOp):
        value = _eval_node(node.operand)
        return +value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        op = node.op
        if isinstance(op, ast.Add):
            return left + right
        if isinstance(op, ast.Sub):
            return left - right
        if isinstance(op, ast.Mult):
            return left * right
        if isinstance(op, ast.Div):
            if right == 0:
                raise ZeroDivisionError("division by zero")
            return Fraction(left, right) if isinstance(left, int) and isinstance(right, int) else left / right
        if isinstance(op, ast.FloorDiv):
            if right == 0:
                raise ZeroDivisionError("floor division by zero")
            return left // right
        if isinstance(op, ast.Mod):
            if right == 0:
                raise ZeroDivisionError("modulo by zero")
            return left % right
        if isinstance(op, ast.Pow):
            if isinstance(right, int) and right < 0:
                raise _ExpressionRejected(
                    "negative exponents do not produce an integer"
                )
            if isinstance(right, int) and right > _MAX_EXPONENT:
                raise _ExpressionRejected("exponent is too large")
            return left ** right
    raise _ExpressionRejected("disallowed syntax: %s" % type(node).__name__)


def _parse_claim(claim):
    if not isinstance(claim, str):
        return None, "claim must be a string"
    text = claim.strip()
    if not text:
        return None, "claim is empty"
    if not _CLAIM_RE.match(text):
        return None, "claim is not an integer string: %r" % (claim,)
    return int(text), ""


def verify(claim: str, expression: str) -> dict:
    """Recompute ``expression`` and check it equals ``claim``.

    Returns ``{"ok": bool, "computed": int | None, "claimed": int | None,
    "reason": str}``.  ``ok`` is true only when the restricted expression
    parses and evaluates to an integer that equals the parsed claim.
    """
    computed = None
    claimed, claim_error = _parse_claim(claim)
    reason = ""
    expression_ok = False

    if not isinstance(expression, str) or not expression.strip():
        reason = "rejected expression: expression must be a non-empty string"
    else:
        try:
            tree = ast.parse(expression, mode="eval")
            _check_ast(tree)
            value = _eval_node(tree)
            if isinstance(value, Fraction):
                if value.denominator != 1:
                    reason = (
                        "expression did not evaluate to an integer: %s" % value
                    )
                else:
                    computed = value.numerator
                    expression_ok = True
            elif isinstance(value, bool) or not isinstance(value, int):
                reason = (
                    "expression did not evaluate to an integer: %r" % (value,)
                )
            else:
                computed = value
                expression_ok = True
        except _ExpressionRejected as exc:
            reason = "rejected expression: %s" % exc
        except ZeroDivisionError as exc:
            reason = "rejected expression: %s" % exc
        except (SyntaxError, ValueError, OverflowError, TypeError, MemoryError) as exc:
            reason = "rejected expression: %s" % exc

    if claim_error:
        if expression_ok:
            reason = claim_error
    elif expression_ok:
        if claimed != computed:
            reason = "claim %d does not match computed %d" % (claimed, computed)
        else:
            reason = "claim matches independently computed value"

    ok = bool(expression_ok and claim_error == "" and claimed == computed)
    return {
        "ok": ok,
        "computed": computed,
        "claimed": claimed,
        "reason": reason,
    }
