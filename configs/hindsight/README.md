# Hindsight LLM routing — recorded effective configuration (2026-12-08)

These are the **non-secret** environment files for `hindsight.service`, copied from
`~/.config/hindsight/` so the routing is diffable. Secrets live only in `mini-credential.env` and were
removed here; every `*_API_KEY` line is intentionally absent.

## Why this file exists

The live routing is assembled from three files loaded in a fixed order, and each one sets a *different*
`HINDSIGHT_API_LLM_BASE_URL`. Reading any single file gives a wrong answer; only the last one wins.

| order | file | LLM base URL it sets | model | timeout |
|---|---|---|---|---|
| 1 | `hindsight.env` | `http://127.0.0.1:1235/v1` | `qwen36-35b-a3b-q8-mtp` | 300 s |
| 2 | `local-backend.env` | `http://127.0.0.1:8091/v1` | `hindsight-extract` | — |
| 3 | `mini-route.env` | `https://mini-pc.taila85ffa.ts.net/v1` | `bonsai25-27b-pascal` | 60 s |

**Effective configuration, read from the running process (`/proc/<pid>/environ`) rather than from the files:**

    primary   LLM and RETAIN  ->  https://mini-pc.taila85ffa.ts.net/v1   bonsai25-27b-pascal   timeout 60 s
    failover  LLM and RETAIN  ->  http://127.0.0.1:8091/v1               hindsight-extract     timeout 900 s
    strategy                  ->  {"mode":"failover","cooldown_seconds":60}
    embeddings / reranker     ->  onnx (local, not an LLM route)

## What that means operationally

`127.0.0.1:8091` is the CPU-only `hindsight-extract-llm.service` (Qwen3-4B Q4, `--device none -ngl 0`). It is
the **declared failover leg**, not an accident, and it must not be disabled.

CPU inference therefore appears whenever a primary call fails or exceeds 60 s. Evidence that it does:
`hindsight-api` holds CLOSE-WAIT sockets to `:8091` created after boot, and the journal carries repeated
`slow llm call: scope=retain_extract_facts, model=openai/bonsai2…` lines next to `batch_retain` worker tasks.
Long retention extraction crosses the 60 s primary timeout and lands on the CPU leg, which then has up to 900 s.

The primary itself is healthy: a 511-prompt / 200-completion extraction took 9.6 s (20.8 t/s) using the
service's own key, and `/v1/models` returns 200 listing `bonsai25-27b-pascal`. An unauthenticated probe returns
401 — auth enforcement, not an outage.

## Proposed change (not applied)

Raise the **retain** scope primary timeout so ordinary consolidation stops failing over:

    HINDSIGHT_API_RETAIN_LLM_TIMEOUT=180      # from 60

Reasons to keep it scoped: `retain_extract_facts` is the scope the journal shows crossing 60 s; the general LLM
scope is not. The failover leg, its 900 s timeout and the 60 s cooldown stay exactly as they are, so a genuine
primary outage still degrades to CPU instead of failing.

This is a service configuration change and is deliberately not live: it needs review and an explicit operator
step (`systemctl --user restart hindsight.service`) before it takes effect. Disabling the fallback is not the
fix and must not be done.
