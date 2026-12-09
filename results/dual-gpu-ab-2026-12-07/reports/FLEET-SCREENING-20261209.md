# Fleet screening: the no-Engram candidate, and why Hindsight retain is not failing over

## 1. P1-A — `Yanyun233/Qwen4-35B-A3B-Pi-Agent-v3-Mixed-GGUF`

Repository `cd16f67a362a15e0b9989a225a326040e78a9d27`, `lastModified 2026-12-09T16:23:31Z` (the repo was
still being updated while this screening ran), license apache-2.0.

**The premise does not hold.** The candidate is not a no-PLE configuration. Its own README says:

> Choose **one main GGUF** below + **one shared upstream PLE sidecar** (`PLE-Q4.gguf` 11.52 GB or
> `PLE-Q8_0.gguf` 21.76 GB).

The main GGUFs are quantised with `--no-ple --no-nextn`, which moves the PLE/Engram weights *out of the
main file into a required sidecar* rather than removing the dependency. Total footprint therefore is
IQ3 16.29 GB + PLE-Q4 11.52 GB = **27.8 GB** (or + 21.76 GB = 38.1 GB with PLE-Q8_0), not 16.29 GB.

It is still materially interesting, for a different reason than the directive assumed: its PLE sidecar is
**11.52 GB against the 40.96 GB ngram BF16 PLE** the GPU1 lane maps today. That is a real reduction in
mapped bytes, though file-backed and therefore not the anonymous-memory problem Basalt has.

Lineage differs from ours and this is not an adapter-only comparison:

| | this candidate | GPU1 lane today |
|---|---|---|
| base | `Qwen/Qwen4-35B-A3B` | same foundation family |
| adapter | `jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA` **v3.0**, merged offline FP32→BF16 | `qwen4-pi-agent-v3-lora-f16.gguf`, scale 1.0, applied at runtime |
| quant | imatrix-calibrated mixed precision, four tiers | IQ3_S |
| PLE | sidecar, 11.52 or 21.76 GB | 40.96 GB ngram BF16 |
| hashes | `SHA256SUMS` published; IQ3 = `ad3da6234ae10ca622fd22dac4835e6a9804ce882e3c9e3f07242c7e87112ee0` | pinned |

Disposition: **screened, not promoted.** It does not deliver the memory property that motivated the
screening, and adopting it means re-qualifying a different adapter lineage at a different quantisation,
so it must go through the full model-configuration comparison (ENG05, ENG06, holdout, host memory, tokens
per accepted task) rather than an adapter swap. A worthwhile follow-up, not a shortcut.

## 2. P1-C — Hindsight retention is degraded, and the failover is structurally unable to engage

Live state at 16:35 UTC. Effective environment of the running unit (last `EnvironmentFile` wins, so
`mini-route.env` overrides `local-backend.env`):

    primary    https://mini-pc.taila85ffa.ts.net/v1   bonsai25-27b-pascal   timeout 60 s   retries 0
    failover   http://127.0.0.1:8091/v1               hindsight-extract     timeout 900 s
    strategy   {"mode":"failover","cooldown_seconds":60}

Observed: 14 `TimeoutError`/connection errors in 40 minutes; one `batch_retain` op stuck at
`stage=llm.openai.retain_extract_facts` for 315 s with `attempt=1/1`; four ops pending. The failover lane
itself is healthy — a direct probe of `:8091` returned `200` in 0.55 s.

The mechanism is in `hindsight_api/engine/multi_llm.py:56`:

    def _should_failover(exc):
        if isinstance(exc, OutputTooLongError): return False
        return isinstance(exc, Exception)      # CancelledError is BaseException -> never fails over

and the recorded exception is `asyncio.CancelledError <- ssl.SSLWantReadError`. A member's own timeout
surfaces as `CancelledError`, which is a `BaseException`, so it propagates unchanged and **the declared
failover is skipped**. The docstring already says "timeouts after a member's own retries" should fail
over — the implementation does not do that for this timeout shape.

Consequences: retain ops neither succeed on the primary nor move to the healthy local lane; they sit
until the worker retries. This is a silent availability loss, not a slow path.

Not changed: the 60 s timeout (the owner warned against raising it without evidence, and the evidence
here says the timeout is being hit, not that the ceiling is wrong) and the route order. The corrective
change belongs in the failover predicate or in how the retain timeout is raised, and needs its own test:
force a primary timeout with a long retain and assert the second member is tried.

Reconciliation for the record: the successful three-fact extraction reported earlier was served by the
**primary, `bonsai25-27b-pascal` on the MINI-PC**, not by the 4B. `qwen3.5:4b` (`:18434`) appears only in
`local-backend.env` and is overridden by the effective route; it is not in the chain today.
