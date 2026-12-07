# BASALT DeepSeek-V4.1-Flash UD-IQ1_M — dual RTX 5090 integration and rapid tuning (2026-11-18)

## Scope

- Engine: BASALT v0.4.1 (`jesdga95/basalt`, release archive sha256 `faf89c24…4199b`, verified against the release digest).
- Model: `DeepSeek-V4.1-Flash-1017-UD-IQ1_M.basalt` from `jesdga/DeepSeek-V4.1-Flash-1017-Basalt`, revision `b1f11c75`, size 259,973,824,987 bytes, LFS SHA-256 `1cd706a3…8ae942`.
- Served only through Llama Swap at `127.0.0.1:8080` as alias `basalt-deepseek-v41`. The benchmark harness calls only the gateway.
- Lease: BASALT ran under `lease_guard_v2.sh --gpus 0,1`, which holds the global and per-GPU locks for the life of the process. Ledger files record pid and argv.

## Configuration (baseline: intended config; only context length observed as effective)

Intended arguments from the config file: `--gpu 0,1 --max-context 131072 --kv fp8 --ram-reserve-mib 8192 --expert-cache auto --parallel 1`, with speculation at the engine default.

Observed effective state: `/health` reported `max_context: 131072` and `loaded: true`. The API does not echo speculation, RAM reserve, KV type or expert-cache settings, and no immutable per-run config copy or engine startup receipt was captured. Those settings are therefore **intended (from the config file), effective UNVERIFIED**.

## Results (9 timed runs per candidate: 3 fixtures × 3 repetitions, one warmup per fixture)

Fixtures: coding (merge_intervals, 200 tokens), structured JSON (96 tokens), reasoning (train catch-up, expected `12:00`, 160 tokens). Temperature 0.

| Candidate | Predicate pass (historical; not code correctness) | Mean decode tok/s | Min-max decode | Mean prefill tok/s (noisy) | swap-in pages | swap-out pages | Memory PSI after |
|---|---|---|---|---|---|---|---|
| A baseline (spec default, RAM reserve 8192) | 9/9 | 31.06 | 17.6-38.3 | 696.1 | 153 | 955 | some avg10=0.00 avg60=0.06 avg300=0.01 |
| B speculation --spec 3 | 9/9 | 31.66 | 24.5-41.7 | 466.3 | 368 | 910 | some avg10=0.00 avg60=0.06 avg300=0.04 |
| C RAM reserve 6144 (spec default) | 9/9 | 30.90 | 23.7-36.7 | 413.3 | 3358 | 338 | some avg10=1.60 avg60=0.80 avg300=0.24 |

## Correctness status of the historical results (corrected 2026-12-07, PR #29 reviews R1-R2)

The JSON files in `results/` are kept exactly as recorded. Their `correct` field comes from the earlier harness revision, whose checks were weak predicates:

- coding: the substring `def merge_intervals` was present. A function that always returns `[]` would pass.
- structured: some `{...}` span parsed as JSON and contained the keys `name`, `ports` and `enabled`. Wrong types or values, and surrounding prose, would pass.
- reasoning: the substring `12:00` or `noon` was present. A denial such as "not 12:00" would pass.

The historical runs also kept only the first 160 characters of output and no `finish_reason`. Every coding run reached the 200-token cap (`completion_tokens` = 200), so the code was probably truncated. Correctness cannot be reconstructed from this record.

- **Historical 9/9 per candidate (27/27) = predicate passes only.** Coding behaviour is **UNVERIFIED**. Structured and reasoning answers are also unverified against the strict checks. None of these runs is relabelled as failed.
- Decode, prefill and swap measurements are unaffected by this correction. An independent recomputation from the JSON gives mean decode tok/s of A 31.05556, B 31.65556 and C 30.90000.

The harness (`bench/bench_basalt.py`, revision R2-2026-12-07) is fixed for future runs only. It stores the full response text, `finish_reason`, usage and raw timings, and requires `finish_reason == "stop"`, so a truncated answer fails. It checks the exact JSON contract (keys, types and values, no prose). It checks the reasoning answer with a **limited lexical predicate**: the first stated clock time must be 12:00, no retraction marker (`retract`, `take that back`, `incorrect`, `wrong`, `false`, `not 12:00`) may appear after it anywhere in the answer, and no stray clock times are allowed. That predicate is not a proof of correctness.

Coding answers are checked **structurally only**: one extractable code block, exactly one top-level `merge_intervals` definition, allowlisted syntax and names, and no binding that shadows an allowlisted builtin or deny-listed name — enforced for function names, function and lambda parameters, and assignment/delete targets — and no dunder names. Candidate code is **never executed**, so coding behaviour is recorded as UNVERIFIED. R2 removed the earlier behavioural evaluator: running model-generated code in-process, or in a child process without filesystem/network isolation, is not an established security boundary. The coding fixture's `max_tokens` is raised from 200 to 512 so answers are not structurally truncated. Offline tests are in `tests/`. No new benchmark was run for these corrections.

## Findings

- All 27 timed runs passed the historical predicate checks (see above: predicate passes, coding behaviour unverified).
- Candidate B (`--spec 3`, intended) had different draft-window counts from A (for example reasoning draft_n 20/63/22 → 88/23/75). This is consistent with the setting taking effect, but it is **not proof** that the effective setting was `--spec 3`. The run kept no immutable per-run config or startup receipt, so effective speculation is UNVERIFIED. Its mean decode gain (+1.9%) is inside the run-to-run spread (about 28–42 tok/s), so it was not adopted.
- Candidate C (RAM reserve 6144) did not improve decode (30.9 vs 31.1 tok/s) and raised swap-in from 153 to 3,358 pages, so it was rejected.
- Candidate D was not run: no profiling result identified a clear bottleneck, and the next change was not expected to clear the 5–10% threshold.
- Selected configuration within this evidence record: **baseline (A)**. This is not a model promotion. Any live promotion or qualification needs separate resource and qualification admission.

## Not measured (reported as unavailable)

- Cold-load time and TTFT per request (only total wall time is recorded).
- Draft acceptance counts (the response did not report `draft_accepted_n`).
- CPU utilization and CPU expert-processing time.
- NVMe expert-read traffic and expert-cache miss counts.
- 128K prompt acceptance: the configured 131,072 context is confirmed through `/health`, but no prompt of that length was sent.

## Integrity

Full-file SHA-256 matched the official LFS value on two consecutive reads of the final file. Earlier full-file reads on this host disagreed with each other and with the official hash, and the cause was not found. The kernel log shows no NVMe or filesystem errors, but the host has no ECC memory. The 132 GB `experts` section was not verified; the metadata, tokenizer, dense, dense-index, and layout sections all passed BASALT's internal SHA-256 check.

The earlier full-file mismatch remains **unexplained and unresolved**. The two final matching hashes do not explain it. No further ~260 GB rehash was performed for this correction, and none is to be run without separate resource admission.

## Integration notes

- Llama Swap entry added (`basalt-deepseek-v41`, `ttl: 0`, `unloadTimeout: 15`), with all 22 existing model keys present. The historical installer checked only key sets. The corrected `llama-swap/insert_basalt_entry.py` parses and validates before any write and rejects duplicate keys. It compares full existing definitions and other top-level keys, and treats an identical existing entry as a no-op. It refuses conflicting entries and in-place (same-file) edits, and writes atomically so a failed run leaves the destination untouched. It was not re-applied to the live config. Live config backup kept on the workstation.
- Switching test: after unloading BASALT, a request to the CPU model `cpu-supervisor-q35-2b-abl` returned HTTP 200 in about 2.6 s, and the GPUs stayed idle.
- Engram "direct NVMe" I/O was requested in the spec. This release does not expose such a flag, so the default was used.
- The winning config is `config/basalt_config.candidateA-baseline.json`. The server was unloaded at the end of the run and both GPUs are idle.
