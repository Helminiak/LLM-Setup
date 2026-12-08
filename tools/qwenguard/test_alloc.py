"""Boundary tests for context-aware allocation.

max_tokens is TOTAL generation (thinking included), verified empirically.

Policy revised 2026-12-07 after independent review: the answer reserve is a PREFERENCE,
capped by what the effective budget can hold beside the minimum reasoning, and MIN_ANSWER
is the single condition that refuses a turn. Invariants under test for an ACCEPTED
allocation are therefore:
    reasoning_budget + answer_space == max_tokens
    answer_space >= MIN_ANSWER (512)
    max_tokens <= remaining
    reasoning_budget >= min_reasoning (256)
A turn is refused only when fewer than MIN_ANSWER tokens can be reserved for the reply.
"""
import sys
import unittest

import os
import subprocess

import alloc
from alloc import allocate, MAX_REASONING

CTX = 131072
RESERVE_A = 8192
RESERVE_T = 1024


def main():
    """Run the allocation invariant checks; return a process exit code."""
    fails = []


    def check(name, cond, detail=""):
        if cond:
            print(f"PASS {name}")
        else:
            print(f"FAIL {name} :: {detail}")
            fails.append(name)


    # 1. ordinary: reasoning honoured, answer space >= reserve
    r = allocate(CTX, 10_000, 16384, has_tools=True)
    check("ordinary/ok", r["ok"] is True, r)
    check("ordinary/pass", r["action"] == "pass", r)
    check("ordinary/reasoning", r["reasoning_budget"] == 16384, r)
    check("ordinary/answer_space_ge_reserve", r["answer_space"] >= RESERVE_A + RESERVE_T, r)
    check("ordinary/max_tokens_le_remaining", r["max_tokens"] <= CTX - 10_000, r)

    # 2. no tools frees the tool reserve: at a near-full prompt more reasoning is allowed
    r_nt = allocate(CTX, 118_000, 16384, has_tools=False)
    r_wt = allocate(CTX, 118_000, 16384, has_tools=True)
    check("notools/allows_more_reasoning",
          r_nt["reasoning_budget"] > r_wt["reasoning_budget"], (r_nt, r_wt))
    check("notools/reserve_is_smaller",
          r_nt["answer_space"] == RESERVE_A and r_wt["answer_space"] == RESERVE_A + RESERVE_T,
          (r_nt, r_wt))

    # 3. near-full: reasoning clamped, answer space still >= reserve
    r = allocate(CTX, 118_000, 16384, has_tools=True)
    check("nearfull/ok", r["ok"] is True, r)
    check("nearfull/clamped", r["action"] == "clamp", r)
    check("nearfull/reasoning_reduced", r["reasoning_budget"] < 16384, r)
    check("nearfull/answer_space_above_floor", r["answer_space"] >= 512, r)
    check("nearfull/answer_fills_budget",
          r["reasoning_budget"] + r["answer_space"] == r["max_tokens"], r)

    # 4. near-tight: answer space is never starved below the floor
    r = allocate(CTX, 126_000, 16384, has_tools=True)     # 5072 remaining
    check("tightish/ok", r["ok"] is True, r)
    check("tightish/answer_at_or_above_floor", r["answer_space"] >= 512, r)
    check("tightish/answer_fills_budget",
          r["reasoning_budget"] + r["answer_space"] == r["max_tokens"], r)

    # 5. fail closed only when fewer than MIN_ANSWER tokens can be reserved (768 = 256 + 512)
    r = allocate(CTX, CTX - 700, 16384, has_tools=True)
    check("tight/fails_closed_when_no_room", r["ok"] is False, r)
    check("tight/reason", ("insufficient context" in r["detail"] or "no answer space" in r["detail"]), r)

    # 6. exact acceptance boundary: 768 remaining accepts, 767 refuses
    r = allocate(CTX, CTX - 768, 16384, has_tools=True)
    check("boundary/at_floor_ok", r["ok"] is True, r)
    check("boundary/reasoning_is_min", r["reasoning_budget"] == 256, r)
    check("boundary/answer_is_floor", r["answer_space"] == 512, r)
    r = allocate(CTX, CTX - 767, 16384, has_tools=True)
    check("boundary/one_token_past_fails", r["ok"] is False, r)

    # 7. prompt already overflows
    r = allocate(CTX, CTX + 5, 16384, has_tools=False)
    check("overflow_ctx/fails", r["ok"] is False, r)

    # 8. small request honoured exactly when it fits
    r = allocate(CTX, 10_000, 2048, has_tools=False)
    check("small/pass", r["action"] == "pass", r)
    check("small/value", r["reasoning_budget"] == 2048, r)
    check("small/answer_space_ge_reserve", r["answer_space"] >= RESERVE_A, r)

    # 9. requested None -> max reasoning
    r = allocate(CTX, 10_000, None, has_tools=False)
    check("none_request/max", r["reasoning_budget"] == MAX_REASONING, r)

    # 9b. an explicit client budget above the policy default is honoured, not capped
    r = allocate(CTX, 10_000, 32768, has_tools=False)
    check("client_budget_gt_default/pass", r["action"] == "pass", r)
    check("client_budget_gt_default/value", r["reasoning_budget"] == 32768, r)
    check("client_budget_gt_default/invariant",
          r["reasoning_budget"] + r["answer_space"] == r["max_tokens"], r)

    # 9c. the window ceiling still bounds a declared budget. remaining=40000 -> max_tokens
    # 40000, reserve 8192, reasoning_ceiling 31808: below the 32768 asked for, above the
    # 24576 unbudgeted default, so the exact value distinguishes "capped by window" from
    # "capped by policy default" and from "not capped at all".
    r = allocate(CTX, CTX - 40_000, 32768, has_tools=False)
    check("client_budget_window_bound/value", r.get("reasoning_budget") == 31808, r)
    check("client_budget_window_bound/clamp", r.get("action") == "clamp", r)
    check("client_budget_window_bound/answer", r.get("answer_space") == 8192, r)
    r = allocate(CTX, CTX - 40_000, None, has_tools=False)
    check("unbudgeted_window_40k/policy_default", r.get("reasoning_budget") == 24576, r)

    # 9d. zero / negative / bool / non-int declared budgets are caller errors: refused, never
    # silently promoted to the unbudgeted maximum.
    for bad_budget in (0, -1, -4096, True, False, 4096.0, "4096"):
        r = allocate(CTX, 1000, bad_budget, False)
        check(f"client_budget_invalid/{bad_budget!r}/refused", r.get("ok") is False, r)
        check(f"client_budget_invalid/{bad_budget!r}/no_budget",
              "reasoning_budget" not in r, r)
        check(f"client_budget_invalid/{bad_budget!r}/detail",
              "invalid client reasoning budget" in r.get("detail", ""), r)
    # ...while the smallest valid budget still passes and lands on the floor
    r = allocate(CTX, 1000, 1, False)
    check("client_budget_one/floor", r.get("ok") is True and r["reasoning_budget"] == 256, r)

    # 10. global invariant sweep
    bad = []
    for prompt in range(0, CTX + 8192, 499):
        r = allocate(CTX, prompt, 16384, has_tools=True)
        if not r["ok"]:
            continue
        if r["reasoning_budget"] + r["answer_space"] != r["max_tokens"]:
            bad.append(("reasoning+answer!=max_tokens", prompt, r))
        if r["answer_space"] < 512:
            bad.append(("answer<floor", prompt, r))
        if r["max_tokens"] > CTX - prompt:
            bad.append(("max_tokens>remaining", prompt, r))
        if r["reasoning_budget"] < 256:
            bad.append(("reasoning<min", prompt, r))
    check("sweep/invariants_hold", not bad, bad[:2])

    # 11. unknown context refused
    check("unknown_ctx/refused", allocate(None, 1000, 16384, False)["ok"] is False)
    check("bad_prompt_count/refused", allocate(CTX, -1, 16384, False)["ok"] is False)

    print()
    print(f"{len(fails)} failure(s)" if fails else "ALL ALLOCATION TESTS PASSED")
    return 1 if fails else 0


class TestAllocationChecks(unittest.TestCase):
    """Discoverable wrapper: unittest discovery must exercise every allocation check.

    The import-time sys.exit() removal was correct, but it left this module with zero
    discoverable tests, so `unittest discover` silently stopped covering the allocation
    invariants. This wrapper keeps the import safe and the coverage real.
    """

    def test_all_allocation_checks_pass(self):
        self.assertEqual(main(), 0, "allocation checks reported failures; see captured output")


class TestProxyDefaultWiring(unittest.TestCase):
    """The proxy passes max_reasoning= explicitly, so alloc.MAX_REASONING only reaches
    production if qwenguard.py derives its default from it. Checked in a fresh interpreter
    with QG_MAX_REASONING removed, so neither the test environment nor another test's import
    of qwenguard can mask a hard-coded default."""

    def _proxy_default(self, extra_env=None):
        here = os.path.dirname(os.path.abspath(__file__))
        env = {k: v for k, v in os.environ.items() if not k.startswith("QG_")}
        env["QG_METRICS"] = os.devnull
        env.update(extra_env or {})
        out = subprocess.run(
            [sys.executable, "-I", "-c",
             "import sys; sys.path.insert(0, sys.argv[1]); import qwenguard as q; "
             "print(q.MAX_REASONING)", here],
            env=env, capture_output=True, text=True, timeout=60, check=True)
        return int(out.stdout.strip().splitlines()[-1])

    def test_policy_value_is_24576(self):
        self.assertEqual(alloc.MAX_REASONING, 24576)

    def test_proxy_default_is_alloc_policy_value(self):
        self.assertEqual(self._proxy_default(), alloc.MAX_REASONING)
        self.assertEqual(self._proxy_default(), 24576)

    def test_env_override_still_honoured(self):
        self.assertEqual(self._proxy_default({"QG_MAX_REASONING": "12345"}), 12345)


if __name__ == "__main__":
    # Only execute when run as a script. Executing at import time made
    # `python -m unittest test_alloc <others>` exit during import with status 0, so every later
    # module was silently skipped while the command still looked green.
    sys.exit(main())
