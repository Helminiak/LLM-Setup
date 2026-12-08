# Research reconciliation — 2026-12-07

## What the directive asked for

Reconcile today's "Daily LLM Frontier Review" and "Qwen4 LoRA Intelligence" outputs, inspect new
evidence, and introduce a new experiment only if it addresses a demonstrated failure or offers a
credible material improvement.

## What I could actually obtain

Both are **ChatGPT scheduled automations**, not local Hermes cron jobs (already established under
HOLD-04). They produce their output inside ChatGPT, not as files on this host, and no copy was
supplied with the directive and none is reachable from this machine.

**Limitation, stated plainly: I did not read those two reports.** Nothing in this document is
derived from them, and I have not represented their conclusions as evidence. Recreating the jobs
locally would duplicate an existing automation, which the directive explicitly forbids.

Instead I verified the specific claims the mission was told to investigate, directly against the
publishers' artifacts. That is stronger evidence than a summary of them anyway.

## What was verified directly

| claim from the research leads | verification | result |
|---|---|---|
| Dec 7 MTP weight update exists | `mtp-patch/mtp-patch-20261207.json` in the GSQ-RCO repo | **TRUE** — MTP `blk.40` from base commit `e45bb95`, patch sha256 `05cb20f2…`, per-file old→new hashes |
| IQ3_XXS is available as a candidate | HF tree + download + sha256 | **TRUE** — 15,537,914,144 B, sha256 `6c9edd5e…` matches published `new_sha256` |
| MATLOWAI KVLink Glue DPO v4 exists with a reported token reduction | repo, artifact, GGUF metadata, live differential test | **TRUE and testable** — see `LORA_V4_20261207.md` |
| AntonDziuin GDN-SAPO v3 Cycle 15 | repo resolution + HF search | **NOT FOUND** — repo does not resolve, `gdn_lora_v3_cycle_15` returns no models |
| Brisk Qwen4 coding adapter | repo resolution + HF search | **NOT FOUND** |

## Experiments introduced, and why

Only two new experiments were started today, both because a demonstrated limitation or a credible
material improvement justified them:

1. **IQ3_S vs IQ3_XXS at matched revision.** Justified by §10 and by the fact that the installed
   build and the fresh download differed in *two* variables (quantization *and* MTP layer) — a
   confound that would have invalidated the comparison.
2. **MATLOWAI v4 adapter.** Justified by a concrete, checkable claim (thinking-token reduction) on a
   base model we run, with a 36.91 MiB artifact that loads reversibly.

## Experiments deliberately not started

- **Q2_K_XL and IQ3_XXS on the Mac.** The binding constraint there is 16 GiB of unified memory, not
  quantization choice; testing another quant would not have changed the answer.
- **The new-build IQ3_S at scale.** Old vs new already trade cases; adopting it on the strength of a
  rebuild would be a guess. Recorded as a next experiment instead.
- **Any new model download beyond the three already verified.** No demonstrated failure pointed at
  one.

## Deferred opportunities

1. GDN-SAPO v3 Cycle 15 and the Brisk adapter, if the owner can supply exact repository identifiers
   rather than names.
2. New-build IQ3_S across a wider task set, to decide on the Dec 7 MTP patch.
3. Five-plus repetitions per case for the LoRA v4 decision.
