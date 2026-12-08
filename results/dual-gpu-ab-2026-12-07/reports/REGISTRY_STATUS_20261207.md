# Experiment registry — verified upstream state and dispositions

Checked 2026-12-07 16:33 ET with `runners/verify_upstream.py` (existence and exact revision only — no
downloads). A card is not dispatched against a source that has not been confirmed to exist at a known
revision.

| ID | source | verified revision | state | disposition |
|---|---|---|---|---|
| EXP-00 | local control layer | this repo | **DONE / ongoing** | guard, alloc, integrity, dispatch tick; PR #42 |
| EXP-01 | `jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA` | `08c9142cf20b` | **READY** | 2,184 downloads, public, not gated. Next adapter experiment. |
| EXP-02 | none (request setting) | n/a | **READY** | reasoning-effort baseline; needs a free lane |
| EXP-03 | local adapter (`ffd038b2…`) | n/a — upstream repo name not valid | **HOLD** | the adapter is already local and validated; upstream lookup was a wrong guess, not a missing artifact |
| EXP-04 | `harness-hub/…hermes-adapted-xhigh-preview` | `eec5d84dd91d` | **SCREENED — low confidence** | **0 downloads**, created today; author claims unproven. Do not spend a lane until at least one independent report exists. |
| EXP-05 | none (sampling) | n/a | **PARTIAL** | temp sweep at fixed effort still outstanding; temp 0 diagnostic only |
| EXP-06 | IQ3_S vs IQ3_XXS | local | **DONE (this cycle)** | freeze suite: tie, 1 draw each; real world 9/9 + 31/31 both; **engineering reliability: XXS 3/3 vs IQ3_S 10/10**, no accuracy gain, 1,026 MiB saving insufficient → challenger retained |
| EXP-07 | adapter strength | local | **BLOCKED** | depends on a promising adapter; none yet |
| EXP-08 | Q8 n-gram vs BF16 | local | **PARTIAL** | GPU0 runs Q8 engram, GPU1 BF16; not yet an isolated A/B |
| EXP-09 | Dec-07 MTP patch | local (`mtp-patch-20261207.bin`) | **READY** | isolate old vs new MTP off/1/2 on a copy |
| EXP-10 | `harness-hub/…pi-adapted-xhigh-preview` | `a7ec338e815d` | **SCREENED — low confidence** | **0 downloads**, created today. Same caution as EXP-04. |
| EXP-11 | AntonDziuin conversion | local | **SCREENED** | 48/60 vs 46/60 earlier; no demonstrated accuracy gain |
| EXP-12 | `RadixArk/Qwen4-35B-A3B-Dflash2` | `162f0a55c9d0` | **READY (inspect only)** | 42,016 downloads, real interest; needs runtime compatibility check before any build |
| EXP-13 | MacBook Air | local + upstream `44ffdcf79f09` | **DONE / HOLD** | GSQ-RCO IQ2_S unusable upstream (part 2 unpublished); 16 GiB cannot host a 20–38 GiB engram table. 9B incumbent qualified as Mac worker. |
| EXP-14 | adapter discovery | n/a | **NOT STARTED** | registry screen only; GDN-SAPO v3 Cycle15 and Brisk remain UNVERIFIED |
| EXP-15 | validated combination | n/a | **BLOCKED** | requires a confirmed single-variable win first |

## Notes that change scheduling

- Two candidates (EXP-04, EXP-10) were published **today with zero downloads**. The registry says verify
  before trusting author claims. Zero downloads is not proof of bad quality, but it is no evidence either
  — they are queued behind EXP-01, which has real adoption.
- EXP-03's "upstream unavailable" is a bad repo name in my probe, not a missing artifact. The adapter is
  already local and previously validated. Recorded so nobody re-downloads or re-searches it.
- Both RTX lanes are under the frozen qualification interval until 19:56. No experiment that mutates a
  lane may start before then; registry work that needs no GPU continues.
