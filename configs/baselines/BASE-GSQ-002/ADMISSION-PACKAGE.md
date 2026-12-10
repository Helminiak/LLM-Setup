# BASE-GSQ-002 admission package — consolidated, 2026-12-09

Status: **proposal**. `ACTIVE` still names `BASE-GSQ-001`; nothing here is used by the guard,
`launch.sh`, `verify.py` or a running lane. This file is what the owner is asked to approve or refuse.
Independent review of the gate change: **APPROVE as a proposal** at `60bffdc` (third Codex pass;
HIGH-1 closed). **Activation is not approved** — by the reviewer, by this document, or by its author.

## 1. Verified artifact fingerprints (re-hashed today, not quoted)

| artifact | sha256 (first 16) | size |
|---|---|---|
| foundation, MTP-patched copy | `4177fa7433d4f4d9` | 16,613,949,728 B |
| foundation, original (rollback) | `8f6eca998b30c253` | untouched, unmodified |
| Pi-Agent v3.0 LoRA F16 | `a5f6a4c7c62042cf` | in `models/loras/` |
| engram BF16 | `7acac59cc1bc60d7` | 40,960,917,696 B |
| mmproj BF16 | `93d26db1c905ea7f` | — |
| runtime binary | `3c95726a12706a75` | `build-sm120/bin/llama-server`, 1.1.0-dev `72a780e` |

All five were verified against the files they name by streaming SHA-256 (`manifest.json` matched), after
an earlier verification run was OOM-killed mid-way at 05:01 (see `reports/HOST-MEMORY-20261209.md` §1).

## 2. Lane generation and binding

`lanes.json` names `basalt-gpu0.service:19297` and `gsq-lane-gpu1-pi-v3.service:18999`. The guard builds
its port→unit map from that file and refuses an unknown port or a record whose claimed unit contradicts
the map. A release record must carry `baseline_binding {baseline, manifest_sha256, lanes_sha256}` on
**every** authority path, so a trimmed lane map, an edited manifest or an omitted unit no longer
authorise lane work.

## 3. Negative-test matrix (all passing, 48 cases)

| attack | result |
|---|---|
| record without `baseline_binding` | refused |
| binding naming another baseline / stale manifest digest / edited `lanes.json` | refused |
| release record listing a lane not in `lanes.json` | refused |
| record claiming a unit the binding contradicts | refused |
| acceptance file group- or world-writable | refused |
| acceptance with verdict ≠ ACCEPTED, or against another baseline | refused |
| duplicate units or ports in `lanes.json` | refused at load |
| path traversal in a binding field | refused at load |
| stale acknowledgement (> max age) | refused |

Reverting the acknowledgement validation fails two of these; reverting release validation fails three,
so the tests do not pass for the wrong reason.

## 4. Restart persistence — exercised today

    before  pid 1681734  adapter qwen4-pi-agent-v3-lora-f16.gguf  argv_sha 4ee6fcbdcd0a648e  n_ctx 262144
    stop    port 18999 released (0 listeners)
    start   pid 1810394  adapter qwen4-pi-agent-v3-lora-f16.gguf  argv_sha 4ee6fcbdcd0a648e  n_ctx 262144

The lane comes back with byte-identical argv and context. **Caveat, stated plainly:** this exercises the
existing `gsq-lane-gpu1-pi-v3.service` unit, which serves the *unpatched* foundation. 002 differs only in
`-m` (patched copy) and has **no unit of its own yet** — creating that unit is part of activation and was
deliberately not done here, because a unit named in `lanes.json` that serves a proposed configuration is
the activation step itself.

## 5. Production-path evidence

Production profiles now route through the guards (`basalt-worker-gpu0` → `:19097`, `q35-worker-gpu1` →
`:19098`). Guarded and direct were compared on the same request: identical prompt and completion tokens
and finish reason on both lanes; on the eng06-analyser workload the guarded path returned the same
10,818-token completion as the direct port. The guard on GPU0 was silently not counting (Basalt has no
`input_tokens` endpoint) until PR #70; it now records `count_method` and enforces allocation.

**Still open for 002 specifically:** an endurance qualification *through* `:19097` (the campaign's four
hours were measured on the direct port), and a post-run acceptance generated against 002's artifacts
with `--lane-ports "19297:standing,18999:released"`.

## 6. What the owner is asked to decide

1. Approve or refuse `ACTIVE` → `BASE-GSQ-002` (which also acknowledges the guard's data-driven binding).
2. Approve or refuse `MemorySwapMax=0` on `basalt-gpu0` (§4 of the memory report) — a protected service.
3. Approve or refuse an experiment on Basalt's context reservation (524,288 → 65,536/131,072), currently
   forbidden by "preserve accepted context configuration".
4. Choose whether the endurance qualification is repeated through the guarded path before activation.

Nothing in 1-4 is done by this package.
