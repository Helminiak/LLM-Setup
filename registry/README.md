# Qwen4 capability registry

Machine-readable record of Qwen4-35B-A3B derivatives that have been discovered, screened or
qualified for engineering work. Consumed by the supervisor when choosing what to dispatch.

- **Data:** [`qwen4-capabilities.json`](qwen4-capabilities.json)
- **Base model:** `Qwen/Qwen4-35B-A3B`
- **Engine of record:** llama.cpp `72a780e6a` (build `b1-72a780e`)

## Lifecycle

```
DISCOVERED -> SCREENED -> COMPATIBLE -> TESTING -> QUALIFIED -> PRODUCTION
                                                   \-> REJECTED
                                        any -> SUPERSEDED
```

- **DISCOVERED** — exists in the ecosystem; nothing verified locally.
- **SCREENED** — metadata checked (base lineage, licence, artifact format, runtime support). No local run.
- **COMPATIBLE** — artifact loads on our engine; no quality judgement yet.
- **TESTING** — matched-budget qualification running.
- **QUALIFIED** — passed deterministic acceptance on the frozen task ledger at an exact SHA.
- **PRODUCTION** — qualified **and** owner-accepted for dispatch. Separate gate; not implied by QUALIFIED.
- **REJECTED** — failed or architecturally incompatible. Rejection evidence is preserved; do not
  requalify without a material correction addressing the recorded failure.
- **SUPERSEDED** — replaced by a newer entry; kept for lineage.

## Dispatch rule

Hermes may dispatch only entries in `QUALIFIED` or `PRODUCTION`, and only for the
`approved_task_categories` listed on that entry. A `SCREENED` entry is a candidate for testing,
never for production engineering work.

## Ecosystem snapshot (2026-12-06)

1,369 unique repos enumerated via the HuggingFace API. **Capped, not complete** — three of four
queries returned exactly 1000 rows. Classes: 426 GGUF quants, 456 other quants, 413 other,
71 LoRA/adapters, 3 merges; 52 looped/recurrent repos.

The load-bearing finding: of 1,369 repos, **exactly one** adapter is both engineering-oriented and
GGUF-LoRA loadable — `dymoo/Qwen4-35B-A3B-Pi-Hermes-Concise-LoRA`. The 52 looped/recurrent repos
are a **separate compatibility class** requiring a recurrent-capable engine; they cannot be loaded
as conventional LoRA and must not be treated as adapters.

## Adapter runtime support (verified on our engine)

```
--lora FNAME[,FNAME...]        load one or more adapters
--lora-scaled FNAME:SCALE,...  per-adapter scaling
--lora-init-without-apply      load without applying; switch later via /lora-adapters
POST/GET /lora-adapters        runtime selection
```

`GET /lora-adapters` returns `200 []` on the live lane — the endpoint exists but no adapters are
loaded, because the workers were started without `--lora`. **Runtime adapter selection therefore
requires a restart** with `--lora-init-without-apply`; that is a bounded experiment at an
authorised boundary, not a hot change.

## What this registry does not claim

No entry here is a claim of production readiness. `PRODUCTION` on the incumbent reflects that it
is the current working configuration, itself provisional and not independently accepted. Model
configuration intentionally lives here, not in the supervisor SOUL.
