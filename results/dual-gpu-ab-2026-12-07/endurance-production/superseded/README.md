# Invalidated windows

`endurance-20261209T1632-invalid-413.jsonl` — opened 16:32 UTC, stopped after ~3 minutes. The guard
answered HTTP 413 `insufficient_context` / `no answer space` to the probe (max_tokens 256) and the load
worker (max_tokens 192) on BOTH lanes, although ctx was 131072/262144 against a 52-token prompt. Cause:
the allocator refuses any request whose max_tokens is below its answer floor, and the earlier partial fix
matched only the `insufficient context` message shape, not `no answer space`.

The window never represented the intended candidate, so the interval is void rather than partial.
Restarted after the guard fix, same manifest.
