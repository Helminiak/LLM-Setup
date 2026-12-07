# Codex collaboration record — 2026-12-07

Two review rounds against the MacBook Air Codex session while the frozen qualification ran.
Recorded because the directive requires separation of unassisted local performance from
externally assisted performance: **every fix below is Codex-assisted supervisor work and must
never be attributed to the local model's unassisted capability.**

## Session facts

| item | value |
|---|---|
| host | MacBook Air, `herdr-mac-air`, user `rosalandgroves`, macOS 27.2.1, arm64 |
| CLI | `codex-cli 0.174.0` at `~/.local/bin/codex` |
| auth | ChatGPT OAuth (`~/.codex/auth.json`, `auth_mode` chatgpt, **no** `OPENAI_API_KEY` — subscription only, no metered API path) |
| model / effort | `gpt-6.1-sol`, `model_reasoning_effort = medium` |
| sandbox used | `-s read-only` per invocation (the profile default is `danger-full-access`; deliberately overridden for review work) |
| round 1 session | `01a2528f-0f31-7cd3-93e1-050feba8a4c7` (rollout file 17:10:38 local, 366 KB) |
| round 2 session | `01a25292-8a5f-7592-a39e-6dd34db1a7c8` (rollout file 17:14:25 local, 611 KB) |
| token usage | 63,031 and 99,010 tokens reported by the CLI |
| remaining allowance | **NOT OBSERVABLE** — codex-cli 0.174.0 exposes no usage/quota command or endpoint; only rate-limit errors would signal exhaustion |

Operational note: non-interactive ssh has PATH `/usr/bin:/bin:/usr/sbin:/sbin`, which does
**not** include `~/.local/bin`. An earlier claim in this campaign that the Mac had no Codex was
wrong for that reason. Always `export PATH=$HOME/.local/bin:$PATH` on the Mac.

## Round 1 — independent review of BASE-GSQ-001 (16 findings)

Accepted as real and fixed:

| finding | verification |
|---|---|
| BLOCKER: `MANIFEST.sha256` recorded `launch.sh` `356472…` but the file hashed `348e9ec7…` | confirmed by recomputation. Real: the launcher was edited for alias parameterisation after the checksums were generated, so the baseline did not verify as frozen. |
| MAJOR: verifier hashed the binary on disk and read `/props` but never linked either to the serving pid, and never checked argv | confirmed. Correct files with a differently configured process could PASS. |
| MAJOR: an unqualified PASS when artifact hashes were skipped | confirmed. Now PARTIAL, exit 2. |
| MAJOR: `eval` of Python `%r` values is not shell quoting | confirmed. Logic moved into `verify.py`; no parsed value reaches a shell. |
| MAJOR: rollback depended on an untracked unit and accepted any HTTP 200 | confirmed. Units archived under `units/`; rollback now verifies model, context and serving binary hash. |
| MAJOR: the ENG05 grader collapsed its denominator on a crash (printed 0/1) and had no fourth-decimal tie, so HALF-UP passed HALF-EVEN | confirmed: fixed denominator, per-group isolation, tie cases added. |

Recorded rather than fixed (provenance/verifiability, not defects): unlabelled provenance of
manifest fields, `MemoryMax` observed-vs-proposed confusion, and no GGUF split-metadata evidence
for the single-file artifact. All three are now stated explicitly in the manifest instead of
being asserted.

Softened: the DIV-01 claim that the guard's 16,384 reasoning ceiling truncated work. Codex is
right that a completion-token total cannot prove a *reasoning* ceiling bound. What is provable
and now recorded: the ceiling existed, and 141 of 4,633 proxied requests were pinned exactly at
it.

## Round 2 — verify the fixes, plus experiment design (8 findings)

Accepted and fixed:

- verifier ignored `--device` and `CUDA_VISIBLE_DEVICES`. Both lanes run `--device CUDA0`, so the
  env var is the only thing separating them. Negative control now fails loudly on the wrong lane.
- `argv_value` returned the first occurrence: `--batch-size 2048 --batch-size 1` verified as 2048.
  Now last-occurrence plus duplicate rejection.
- `pid_for_port` fell back to argv substring matching, so `--port 189990` could satisfy 18999, and
  a supplied `--pid` was trusted without owning the socket. Now exact socket match, single owner,
  `--pid` validated.
- cgroup check accepted any readable limit — including the 4 GiB cap that OOM-killed this model.
  Now an 8 GiB floor plus a stricter-ancestor check.
- ENG05: Codex demonstrated a rounding variant that scored 27/27. Added a below-half case;
  that variant now scores 27/28. A single-group crash no longer hides the other evidence.
- rollback.sh did not install archived units or verify identity. Now does both.

**Rejected as a false positive:** "BLOCKER — checksum set incomplete, `units/*` entries missing."
Cause was my own review bundle: I copied 6 of the 9 checksummed files to the Mac. In the repo,
`sha256sum -c MANIFEST.sha256` is clean 9/9. Recorded here so the disagreement is auditable.

## Experiment design (round 2, JOB 2)

The useful output was the per-request versus restart-bound split, which the queue had not
specified: sampling, reasoning effort/budget and LoRA scale can vary per request; engram artifact,
KV type, context, flash attention, batch and MTP depth require a server block. Seven server blocks
cover the planned arms. It also recommended 20 paired seeds per task per candidate with GPU
crossover and prefix-cache parity — adopted into `EXPERIMENT_QUEUE_20261207.md`.

Caveat: Codex asserted that this llama.cpp build accepts per-request `reasoning_effort` and
`reasoning_budget_tokens`. That is **not yet verified locally**, and must be tested before any
effort arm is ranked. Probing it during the frozen interval would contaminate the run.

## Round 3 — review of the qualification grader (18,772 tokens)

Third session reviewed `analyse_endurance.py` against the producer and a real ledger sample,
asking only what would make the grade wrong. It found three blockers in the grader's logic
(pooled workloads, pooled lanes, unverified concurrency) and several denominator defects. All
verified against the code and fixed.

The worst defect was mine and it was not in Codex's list: the analyser defaulted to
`endurance2.jsonl`, the explicitly excluded 1.07 h run, while the runbook and the scheduled
close-out call it with no argument. At 19:57 it would have graded the wrong file entirely. The
default is now `endurance_final.jsonl` and the declared window is read from the frozen manifest,
so coverage cannot be silently skipped.

One Codex claim was checked and found unnecessary: it suggested the producer might emit records
without `ts`/`lane`/`workload`, which would raise KeyError. Reviewing endurance2.py, every
request path supplies all three, so no guard was added — a guard would hide a producer bug
rather than surface it.
