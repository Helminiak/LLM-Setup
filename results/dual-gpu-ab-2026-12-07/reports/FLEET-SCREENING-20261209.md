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

## 2. P1-C — CORRECTED: the failover works; the primary is what is failing

**This section previously asserted that the declared failover never fires because `_should_failover`
propagates `CancelledError`. That was wrong, and the correction matters more than the original claim.**
The claim was built on a 40-minute grep for `failover|cooldown|LLM_1`, which does not match what the code
actually logs.

What the log shows over nine hours:

    32x  "LLM member 0 (openai/bonsai25-27b-pascal) failed on call: ; trying it last for 60s; trying next member (1 left)"
    32x  "trying next member"          (every failure advanced)
    12x  "... recovered"               (Claude counted 44 member-0 lines = 32 failed + 12 recovered;
                                        my earlier '3 recovered' came from a tail, not a count)
    0x   member 1 failures

So `_should_failover` does return True here: the provider converts its own timeout into `TimeoutError`
before `_dispatch` sees it, exactly as the docstring says, and the `CancelledError <- SSLWantReadError`
text is the *inner* retry-loop detail that the provider catches and re-raises as a timeout. The fallback
member was tried on every one of the 32 failures and apparently succeeded each time. The earlier "4 ops
stuck for 315 s" reading is consistent with a 60 s primary timeout plus cooldown plus the fallback's own
time, not with a dead failover.

The real defect is narrower and still material: **the primary fails on `call` roughly every one to three
minutes**, always by timing out at its 60 s ceiling, so every retain that runs while the primary is in
cooldown pays that 60 s first. Failover is the safety net working as designed, not the fix.

Consequences to act on, in order:

1. Measure the primary's own latency distribution for retain-sized requests (the MINI Bonsai). If a
   representative extraction needs 60-90 s, the 60 s ceiling guarantees failure on every large batch and
   the right correction is the ceiling and/or the batch size - measured, not guessed, and still not the
   blanket "raise it to 180 s" the owner warned against.
2. Keep the failover exactly as it is; it is doing its job and needs no code change.
3. The 10.5 GB swapped `hindsight-extract` allocation is a separate, still-unmeasured question.

Reconciliation unchanged: the successful extraction was served by the primary, `bonsai25-27b-pascal` on
the MINI-PC; `qwen3.5:4b` (`:18434`) is overridden by `mini-route.env` and is not in the chain.

## 3. Hindsight: the 60 s ceiling cannot fit the work it is asked to do

Claude's read of the installed package (`reviews/claude-hindsight-failover-20261209.md`) plus the journal
closes this without touching code:

- The provider's own `asyncio.wait_for(..., timeout=self.timeout)` at
  `openai_compatible_llm.py:1417` is what raises `TimeoutError`, and CPython 3.12's `timeout.__aexit__`
  converts the inner cancel into exactly that shape. A genuine parent cancel is *not* converted, so the
  conversion is correct in both directions. Nothing in the failover predicate needs changing.
- The 32 logged failures are right-censored at 60 s: they say completion took longer than 60 s, nothing
  more. The 60-second spacing between them is the cooldown counting down, not 32 separate outages.
- **Member 1's successful retain calls take 550-697 s each.** With `HINDSIGHT_API_RETAIN_MAX_COMPLETION_TOKENS=4000`
  and a ~6-7 tok/s model, a full retain extraction is ~600 s of generation.

So the primary is configured with a 60 s deadline for work that needs ~600 s, and the fallback has 900 s.
The primary can never finish a full retain; every retain therefore pays a 60 s timeout and then ~10
minutes on the fallback. Raising the ceiling to the 180 s the owner pre-emptively ruled out would still be
wrong by a factor of three.

The evidence-backed options, none of them deployed during the endurance window:

1. Set the retain member timeout to match the measured work (~900 s, the same budget the fallback already
   uses) and let the primary serve retains.
2. Or deliberately keep the primary out of the retain chain and send retain to the lane that can finish.
3. Or reduce `RETAIN_MAX_COMPLETION_TOKENS` so a retain fits the deadline - which trades extraction
   completeness for latency and needs its own measurement.

Choosing between these needs one number the journal cannot give: whether the primary completes a 4000-token
retain at all, and in what time. That is a single shadow request against the MINI, not a load campaign.

One real defect remains from Claude's decision table, and it is a code change: when a cancel has already
been requested but the member raises an `Exception` first (a closed-client `APIConnectionError`, or a
timeout racing a cancel), `_dispatch` fails over and starts a 900 s fallback call under a task that is
being cancelled - and cools the primary on the way out.
