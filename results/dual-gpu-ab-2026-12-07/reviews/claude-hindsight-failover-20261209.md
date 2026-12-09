# Hindsight 1.1.0 retain failover — analysis (2026-12-09, read-only)

Paths relative to `site-packages/hindsight_api`. Python 3.12.15. Nothing restarted, edited or loaded.

## 1. Which timeout produces `TimeoutError [CancelledError <- SSLWantReadError]`
The provider-local `asyncio.wait_for(..., timeout=self.timeout)` in `OpenAICompatibleLLM.call`.
Retain passes `response_format`, so it is the branch at `engine/providers/openai_compatible_llm.py:1417`:
`response = await asyncio.wait_for(self._request_client().chat.completions.create(**call_params), timeout=self.timeout)`
(1499 is the free-form twin, 1859 is `call_with_tools`; 1942 and 1589 are the `except (APIConnectionError, TimeoutError)` handlers that re-raise at `max_retries=0`.)

Why this one: the SDK's own deadline would surface as `openai.APITimeoutError` ("Request timed out."). A bare `TimeoutError` with a `CancelledError` cause is what 3.12 `wait_for` → `timeouts.timeout().__aexit__` produces: `if self._task.uncancel() <= self._cancelling and exc_type is CancelledError: raise TimeoutError from exc_val`. The `CancelledError` is the deadline's own cancel of the in-flight read (its `__context__` is `SSLWantReadError`); `describe_llm_error` just prints the chain.

Is a provider-local deadline represented as parent cancellation? No. It leaves the provider as `TimeoutError` (an `Exception`). A real parent cancel makes `uncancel() > _cancelling`, so the `CancelledError` propagates unconverted. The conversion is correct in both directions. `_should_failover`'s docstring and behaviour match. Do not change it for this symptom.

## 2. Which methods involve failover
Only `call` in the logs: 32 `failed on call`, 0 `call_with_tools`, 0 member-1 failures.
- Retain extraction: `engine/retain/fact_extraction.py:2160` `llm_config.call(...)`, scope `retain_extract_facts`, goes `ConfiguredLLMProvider.call` (`llm_wrapper.py:1874`) → `MultiLLM.call` → `_dispatch("call")`. `bank_utils.py:631` also uses `call`. `call_with_tools` → `_dispatch` as well.
- Bypass `_dispatch` (no failover): `batch_provider_impl` / `supports_batch_api` (explicitly first-capable member, by design); `member_for_metadata` (metadata mode routes to one member, `_member_order` returns `[0]`); every attribute reached via `__getattr__` (delegates to member 0); `verify_connection` (no-op). Not on the current failover-mode retain path, but batch retain would not fail over.

## 3. Primary latency, from the journal only
```
J='journalctl --user -u hindsight.service --since "9 hours ago" --no-pager -o short-iso-precise'
eval $J | grep "failed on call" | awk '{print $1}'      # then consecutive-gap stats
eval $J | grep -E "slow llm call" | grep retain_extract_facts
```
32 failures. 19 of 21 consecutive gaps under 120 s are 60.00–60.02 s; the rest are 78.35 and 112.35 s. This is a countdown of one cooldown, not 32 independent outages (the logged cooldown steps 240, 180, 120, 60 and 480, 420). Failures are right-censored at the 60 s ceiling: each tells us only that completion time > 60 s. Successes (3 `recovered`, plus calls that never log) are completions < 60 s. So the primary is bimodal or heavy-tailed around the ceiling; the true completion time of the 32 is unobserved (> 60 s, bounded only by wedged-vs-slow, which the journal cannot separate). The `SSLWantReadError` shows the read was still waiting, not reset. Raising the ceiling is one hypothesis, not a finding. Cost of fallback: member 1 `slow llm call` lines show 550–697 s per retain call, so each primary miss costs ~10 min of CPU work. I did not resolve why failures in a run are spaced exactly 60 s (concurrent in-flight calls dispatched while member 0 was not yet cooling is the likeliest reading).

## 4. 7-way decision table (actual code)
`_dispatch` catches `BaseException` (`multi_llm.py:199`), then `_should_failover` (`:56`) returns `isinstance(exc, Exception)` minus `OutputTooLongError`.

| Case | Arrives in `_dispatch` as | Today | Correct |
|---|---|---|---|
| provider-local timeout | `TimeoutError` (wait_for) / `APITimeoutError` | failover | failover |
| transport failure | `APIConnectionError`, `aiohttp.ClientError`, 5xx | failover | failover |
| user cancellation | `CancelledError` | propagate | propagate |
| supervisor cancellation (worker/poller) | `CancelledError` | propagate | propagate |
| parent-task cancellation | `CancelledError` | propagate | propagate |
| overall deadline (outer `asyncio.timeout`) | `CancelledError` inside; `TimeoutError` only outside | propagate | propagate |
| shutdown (`cleanup`, loop closing) | `CancelledError`, **or an `Exception` from a closed client** | propagate / **failover** | propagate / **propagate** |

The one real gap: a cancel (parent, deadline, shutdown) already requested, but the member raises an `Exception` first (closed-client `APIConnectionError`, or a timeout racing a cancel). `_dispatch` then fails over and starts a 900 s fallback call under a task that is being cancelled, and also cools the primary.

**Minimal patch (proposal only), `engine/multi_llm.py`, in `_dispatch` after the `except BaseException` line (~:201):**
```python
task = asyncio.current_task()
if not _should_failover(e) or (task is not None and task.cancelling() > baseline):
    raise
```
with `baseline = task.cancelling()` captured before the loop (`~:197`). Also log `describe_llm_error(e)` instead of `e` at `:213`, since today the line reads `failed on call: ;` with no class. `_should_failover` stays unchanged.

Why it does not swallow cancellation: it adds raise conditions only. It never converts a `CancelledError` into a failover. It requires a cancel request newer than this dispatch began, so a legitimate timeout (`cancelling()==baseline`) still fails over. The 60 s ceiling and env are untouched.

## 5. Deterministic tests (seam: `MockLLM` in `engine/providers/mock_llm.py` as members, injected into `MultiLLM(members, strategy)`; `time.monotonic` patched for cooldown; no network)
1. Provider-local timeout: member 0 `call` does `await asyncio.wait_for(asyncio.sleep(1), 0.01)`; assert member 1 result, `_cooldown_until[0]` set.
2. Transport failure: member 0 raises `openai.APIConnectionError`; assert failover.
3. User cancellation: `task.cancel()` while member 0 awaits an Event; assert `CancelledError`, member 1 call count 0, no cooldown.
4. Supervisor cancel: same, cancelled via a parent `TaskGroup`; assert the same.
5. Parent cancel with racing Exception: member 0 body does `asyncio.current_task().cancel(); raise APIConnectionError(...)`; fails today, passes with the patch.
6. Overall deadline: `asyncio.timeout(0.05)` around `MultiLLM.call` while member 0 hangs; assert outer `TimeoutError`, member 1 not called.
7. Shutdown: `cleanup()` closes member 0 mid-call, raising `Exception`; assert no fallback call.
8. Both fail: both raise; assert last exception raised, both cooled, member 1's error surfaced.
9. Exactly-once retention: stub `llm_config` with a counting `MultiLLM`; run `_extract_facts_from_chunk` (`fact_extraction.py:2160` seam) with member 0 failing; assert one successful `call` result consumed and one retain write.
10. No duplicated facts: feed the failed-over result once; assert the fact list equals the member-1 output (no merge of partial member-0 output), keyed by chunk index.
