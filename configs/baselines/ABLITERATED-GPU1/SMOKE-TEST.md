# Limited smoke test — 2026-12-09 22:43-23:15 ET, GPU1 :18998 (now :18996)

Scope: operational usability only. No benchmark campaign, no sampling sweep, no promotion.
Every number below came from the running server on this host; raw artifacts in `evidence/`.

| test | result | evidence |
|---|---|---|
| Model loading | PASS. 16.61 GB weights + shared BF16 PLE + mmproj loaded, MTP draft context created against this file | journal 22:43:07 |
| Model identity | PASS. /props alias `qwen4-35b-a3b-gsq-rco-iq3s-abliterated`, path `...Abliterated-IQ3_S...`, ftype `IQ3_S - 3.4375 bpw`, n_ctx 262144 | evidence/chat-identity.json |
| API health | PASS. /health 200, /props, /slots, /tokenize, /apply-template all served | live |
| Chat completion | PASS. coherent, finish=stop, 124 completion tokens, 278 tok/s decode | evidence/chat-identity.json |
Streaming PASS: 60 data chunks, finish_reason stop, DONE seen.
Reasoning PASS: finish stop, 473 completion tokens, reasoning channel present, no 1024 cap.
Tool calling PASS: finish tool_calls, get_time(timezone=UTC), call id present.
Context PASS: n_ctx 262144 configured; 61812-token request answered exactly (needle 7481-QX), finish stop.
Token accounting PASS: /apply-template + /tokenize 45 == usage.prompt_tokens 45.
Memory PASS: cgroup peak 12.03 GB of 20G cap, VmHWM 7.73 GB, VmSwap 200 MB, no OOM, host available 31.9 GB.
Telemetry PASS: reality dashboard shows GPU 1 + unit + pid while loaded; catalog status unloaded when not resident.
Recovery PASS: unload returned GPU1 to gsq-lane-gpu1-mtp002. Measured restores: 49.2 s and 230.4 s are the committed receipts in evidence/ (the 230.4 s run predates the fix, when the 90 s health wait was shorter than a 262144-ctx cold load); a 51 s restore and a 55 s restore after the fix were observed in the unit journal, not captured as receipts. /props alias exp-local; unit inactive, production active.

Measured performance (same launch flags as production, MTP depth 2):
- decode 163.9 tok/s at 61,812 prompt tokens (committed receipt), 276-278 tok/s on short prompts, 322.1 tok/s on the reasoning task. An earlier uncommitted long-context run measured 242.0 tok/s on a different prompt; it is not used as the claim.
- prefill 7452.5 tok/s at 61,812 prompt tokens (committed receipt); an earlier run of the same probe measured 7265.6; 22.9 tok/s on a 47-token prompt (fixed overhead)
- MTP draft acceptance 0.76-0.96, mean accepted length 2.5-2.9; peak VRAM 25102 MiB of 32607
- load 44.7 s and 47.5 s in the committed receipts (36 s seen on an earlier warm run, 60.2 s on the cold /proc/maps run); production restore after the fix: 42 s to health in the first fixed run, 47 s and 55 s total in the journal

Limitations: no LoRA adapter; no ngram-mod speculative decoding (not in the production lane either);
resident-interval interruption of the 46 h production observation on GPU1 is recorded in
/home/joe/wt-model-storage-20261208/LANE-INTERRUPTION-20261209.md and the lane ledger.

Receipts: evidence/receipts-20261209.json (load, identity, chat, tool call, token accounting, 61812-token context with needle, memory, reality snapshot)
and evidence/recovery-20261209.json. Streaming and reasoning raw responses are evidence/streaming.sse and evidence/reasoning.json.

Independent review finding (CHANGES_REQUIRED at 6b79b63) fixed and re-verified:
- restore waited 90 s per attempt, so a 262144-ctx cold load missed it and needed 3 attempts (230 s total). Now 240 s per attempt, no restart between attempts; re-verified: attempt 1, production healthy 42 s, total restore 51 s.
- drain now needs three consecutive explicit idle readings and fails closed on unknown or malformed data; a claim held by another unit blocks the take; the claim is cleared only after production is healthy.
- hold child stays attached through deactivating, so llama-swap does not consider the model stopped while production is still being restored.
- loading any other llama-swap model evicts this one (default swap group), so a Hermes auxiliary request for q35-gpu1 will hand GPU1 back to production. Expected, not a defect.

Lane port: the smoke test ran on :18998, which the concurrent model-storage campaign also uses
for its eng06 A/B candidates (observed 23:20-23:25 taking GPU1 with a Pi-Agent merged model on
:18998). The lane was moved to :18996 so the two cannot collide on a port. When that campaign
holds GPU1, this lane's ExecStartPre refuses to start ("GPU1 holds N MiB but the production
unit is inactive - unknown resident"), which is the intended fail-closed behaviour; the lane is
simply unavailable until GPU1 is free.

Activation evidence for the inherited optimisations (threads, KV mode, context, CUDA graph
reuse, MTP draft context and acceptance) is in evidence/activation-20261209.json, taken from
this lane's own journal rather than from its launch arguments.
