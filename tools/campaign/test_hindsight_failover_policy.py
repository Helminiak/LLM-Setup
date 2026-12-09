#!/usr/bin/env python3
"""Deterministic tests for Hindsight's multi-LLM failover policy (hindsight-api-slim 1.1.0).

Tests the *installed* package, because that is what the service runs. Each case injects mock members into
`MultiLLMProvider`, so no network, no model and no time is involved.

The load-bearing case is `test_cancel_requested_before_an_ordinary_exception_does_not_fail_over`. Before
the patch in patch_hindsight_failover.py, a cancellation that has already been requested is invisible to
`_should_failover` whenever the member surfaces an ordinary Exception first (closed client, or a provider
deadline racing the cancel). `_dispatch` then starts the next member's call - up to 900 s for retain -
under a task nobody is waiting for, and cools a primary that never failed. That is the only real defect
found in this package's failover; `_should_failover` itself is correct and is left alone.
"""
import asyncio
import os
import sys
import unittest

SITE = "/home/joe/.local/share/hindsight/venv/lib/python3.12/site-packages"
if SITE not in sys.path:
    sys.path.insert(0, SITE)

from hindsight_api.config import LLMStrategyConfig  # noqa: E402
from hindsight_api.engine.multi_llm import MultiLLMProvider  # noqa: E402
from hindsight_api.engine.llm_wrapper import OutputTooLongError  # noqa: E402


class Member:
    """Minimal LLMProvider stand-in: records calls, raises what it was told to."""

    def __init__(self, name, behaviour=None):
        self.provider = "mock"
        self.model = name
        self.calls = []
        self._behaviour = behaviour or (lambda: "ok")

    async def call(self, messages, **kwargs):
        self.calls.append(messages)
        outcome = self._behaviour()
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def strategy(**kw):
    base = {"mode": "failover", "cooldown_seconds": 60}
    base.update(kw)
    return LLMStrategyConfig(**base)


def build(primary, fallback, **kw):
    return MultiLLMProvider([primary, fallback], strategy(**kw))


class FailoverPolicy(unittest.TestCase):
    def test_successful_primary_does_not_touch_the_fallback(self):
        p, f = Member("p"), Member("f")
        self.assertEqual(asyncio.run(build(p, f).call([{"role": "user", "content": "x"}])), "ok")
        self.assertEqual(len(p.calls), 1)
        self.assertEqual(f.calls, [])

    def test_provider_timeout_fails_over(self):
        p = Member("p", lambda: TimeoutError("provider deadline"))
        f = Member("f", lambda: "fallback")
        self.assertEqual(asyncio.run(build(p, f).call([])), "fallback")
        self.assertEqual(len(p.calls), 1)
        self.assertEqual(len(f.calls), 1)

    def test_transport_failure_fails_over(self):
        p = Member("p", lambda: ConnectionError("closed client"))
        f = Member("f", lambda: "fallback")
        self.assertEqual(asyncio.run(build(p, f).call([])), "fallback")
        self.assertEqual(len(f.calls), 1)

    def test_genuine_cancellation_propagates(self):
        p = Member("p", lambda: asyncio.CancelledError())
        f = Member("f", lambda: "fallback")
        with self.assertRaises(asyncio.CancelledError):
            asyncio.run(build(p, f).call([]))
        self.assertEqual(f.calls, [], "a cancelled call must not start the fallback")

    def test_output_too_long_does_not_fail_over(self):
        p = Member("p", lambda: OutputTooLongError("too long"))
        f = Member("f", lambda: "fallback")
        with self.assertRaises(OutputTooLongError):
            asyncio.run(build(p, f).call([]))
        self.assertEqual(f.calls, [])

    def test_cancel_requested_before_an_ordinary_exception_does_not_fail_over(self):
        """The gap: cancel already requested, member raises TimeoutError first."""
        f = Member("f", lambda: "fallback")

        class Racing(Member):
            async def call(self, messages, **kwargs):
                self.calls.append(messages)
                task = asyncio.current_task()
                task.cancel()               # cancellation requested...
                raise TimeoutError("deadline raced the cancel")   # ...but an Exception surfaces

        p = Racing("p")
        provider = build(p, f)

        async def main():
            task = asyncio.ensure_future(provider.call([]))
            await asyncio.sleep(0)
            try:
                return await task
            except asyncio.CancelledError:
                return "cancelled"

        result = asyncio.run(main())
        self.assertEqual(result, "cancelled", "the cancelled task must not resolve with a fallback value")
        self.assertEqual(f.calls, [], "a fallback call must not run under a cancelled task")

    def test_both_failing_surfaces_the_last_error(self):
        p = Member("p", lambda: TimeoutError("primary"))
        f = Member("f", lambda: ConnectionError("fallback"))
        with self.assertRaises(ConnectionError):
            asyncio.run(build(p, f).call([]))
        self.assertEqual((len(p.calls), len(f.calls)), (1, 1), "exactly once each")

    def test_each_member_is_called_at_most_once(self):
        p = Member("p", lambda: TimeoutError("primary"))
        f = Member("f", lambda: TimeoutError("fallback"))
        with self.assertRaises(TimeoutError):
            asyncio.run(build(p, f).call([]))
        self.assertEqual((len(p.calls), len(f.calls)), (1, 1))

    def test_single_member_chain_propagates_without_retry(self):
        p = Member("p", lambda: TimeoutError("only member"))
        provider = MultiLLMProvider([p], strategy())
        with self.assertRaises(TimeoutError):
            asyncio.run(provider.call([]))
        self.assertEqual(len(p.calls), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
