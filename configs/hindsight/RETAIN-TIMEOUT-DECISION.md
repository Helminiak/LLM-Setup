# RETAIN timeout correction — decision and exact change (2026-12-08)

Decision owner: supervisor (inference configuration). Integration: HOLD/Merge agent at the exact SHA of the
commit that carries this file.

## What is actually broken

Not simply "60 s is too short". The RETAIN timeout is declared **twice**, and the later file silently wins:

    local-backend.env:14   HINDSIGHT_API_RETAIN_LLM_TIMEOUT=300
    mini-route.env:21      HINDSIGHT_API_RETAIN_LLM_TIMEOUT=60     <- loaded last, so 60 is effective

So an intended 300 s has been dead configuration since the files were layered. The effective 60 s is why every
long retention extraction ends as a disconnect instead of a completed call.

## Measured evidence (before)

- `hindsight.service` (PID 8579, `:8888`, worker `workstation-pilot`), primary
  `https://mini-pc.taila85ffa.ts.net/v1` / `bonsai25-27b-pascal`, `MAX_CONCURRENT=1`, `MAX_RETRIES=0`, `TIMEOUT=60`.
- **13** `Connection error after 1 attempts: TimeoutError` events between 17:13 and 19:05 (post-boot), e.g.
  18:08:59, 18:21:06, 18:50:58. With `MAX_RETRIES=0` a single attempt is all the primary ever gets.
- A *normal* retain-sized call is fast: 511-prompt / 200-completion took **9.6 s** (20.8 t/s) using the
  service's own key. So the 60 s wall is being crossed by the long tail, not by an unhealthy MINI-PC.

## Change (this commit)

1. `mini-route.env`: `HINDSIGHT_API_RETAIN_LLM_TIMEOUT=60` → **`300`** — the value `local-backend.env` already
   intended, now the only effective declaration.
2. `local-backend.env`: **remove** the duplicate `HINDSIGHT_API_RETAIN_LLM_TIMEOUT` line, so exactly one file
   declares each key. Duplicate keys across layered `EnvironmentFile`s are the defect; leaving two would just
   reproduce this class of bug at the next edit.

Unchanged, deliberately: `HINDSIGHT_API_LLM_TIMEOUT=60` (general/reflect/consolidation), the failover leg
`:8091` with `TIMEOUT=900`, both `MAX_RETRIES=0`, `MAX_CONCURRENT=1`, strategy
`{"mode":"failover","cooldown_seconds":60}`.

## Rejected: a bounded retry on the fallback route

Refused on mechanism, not taste:

- The observed failure is on the **primary**; retrying the fallback cannot address it.
- The fallback is the local CPU service with a 900 s timeout. A retry there doubles CPU work and wall time on a
  leg that is neither contended nor rate-limited (`MAX_CONCURRENT=1`, one caller). It buys no success
  probability.
- A retry on the **primary** would re-queue behind the same single MINI slot (`MAX_CONCURRENT=1`), where the
  stall originates — it would usually reproduce the stall and delay the failover that is already working.
- `MAX_RETRIES=0` plus failover *is* the retry design: one attempt, then the declared secondary. Keeping
  `MAX_RETRIES=0` keeps behaviour bounded and predictable.

## Application (operator step, not part of the merge)

    cp configs/hindsight/mini-route.env      ~/.config/hindsight/mini-route.env
    cp configs/hindsight/local-backend.env   ~/.config/hindsight/local-backend.env
    systemctl --user daemon-reload           # EnvironmentFile is read on start
    systemctl --user restart hindsight.service

Rollback: restore the two files from the previous commit of this repo and restart the same unit.

## Acceptance (after)

Record, for a comparable window: count of `Connection error after N attempts` (expect a fall, not zero — genuine
stalls should still fail over), count of `slow llm call: scope=retain_extract_facts` (expect fewer), and confirm
the CPU leg still receives work when a real primary stall happens (the fallback must not be starved by the
longer timeout). If the error count does not fall, the cause is transport (`SSLError`), not timeout, and the
next step is the route transport, not another number.
