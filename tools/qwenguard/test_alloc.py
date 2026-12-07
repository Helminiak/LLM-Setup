"""Boundary tests for context-aware allocation (corrected max_tokens semantics).

max_tokens is TOTAL generation (thinking included), verified empirically. So the
invariant under test is: reasoning + reserve <= max_tokens <= remaining.
"""
import sys
from alloc import allocate

CTX = 131072
RESERVE_A = 8192
RESERVE_T = 1024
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
check("nearfull/answer_space_preserved", r["answer_space"] >= RESERVE_A + RESERVE_T, r)
check("nearfull/reasoning_plus_reserve_fits",
      r["reasoning_budget"] + RESERVE_A + RESERVE_T <= r["max_tokens"], r)

# 4. THE BUG THAT WAS FIXED: previously answer space collapsed to ~48 tokens here
r = allocate(CTX, 126_000, 16384, has_tools=True)
check("formerly_broken/answer_space_not_starved",
      (not r["ok"]) or r["answer_space"] >= RESERVE_A + RESERVE_T, r)

# 5. fail closed once reserve cannot be honoured
r = allocate(CTX, 122_000, 16384, has_tools=True)
check("tight/fails_closed_when_no_room", r["ok"] is False, r)
check("tight/reason", "insufficient context" in r["detail"], r)

# 6. both reservations present, boundary exact
prompt_at_limit = CTX - RESERVE_A - RESERVE_T - 256
r = allocate(CTX, prompt_at_limit, 16384, has_tools=True)
check("boundary/at_min_reasoning_ok", r["ok"] is True, r)
check("boundary/reasoning_is_min", r["reasoning_budget"] == 256, r)
r = allocate(CTX, prompt_at_limit + 1, 16384, has_tools=True)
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
check("none_request/max", r["reasoning_budget"] == 16384, r)

# 10. global invariant sweep
bad = []
for prompt in range(0, CTX + 8192, 499):
    r = allocate(CTX, prompt, 16384, has_tools=True)
    if not r["ok"]:
        continue
    if r["reasoning_budget"] + RESERVE_A + RESERVE_T > r["max_tokens"]:
        bad.append(("reasoning+reserve>max_tokens", prompt, r))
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
sys.exit(1 if fails else 0)
