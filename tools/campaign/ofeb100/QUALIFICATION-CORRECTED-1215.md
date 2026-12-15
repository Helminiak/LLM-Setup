# OFEB-100 bounded corrected-budget qualification comparison — 2026-12-15

Status: **complete — one bounded comparison, 26 frozen tasks x 2 configurations, once each.**
Historical `QUALIFICATION.json` is unchanged; this block is separate. No production
configuration was changed, no budget sweep or model download was run, and no frontier model
was called. The 20-task holdout was not read or used.

## 1. Protocol (owner-authorized, preflight-verified)

- **Request path.** `qualify_corrected_1215.py` → qualification-only QwenGuard instances
  `:19197` (GPU0) and `:19198` (GPU1) → temporary capture proxies `:19397`/`:19398` →
  production upstream lanes `:19297` (Basalt) and `:18999` (llama.cpp). Production QwenGuard
  processes `:19097`/`:19098` (PIDs 229103/229105) were left untouched; PIDs 1055529/1055530
  were not restarted or reconfigured. Temporary qualification guards/proxies were stopped and
  their ports are free after the run.
- **Budget policy (same both lanes, existing QwenGuard `alloc.py`):** context-aware
  `RESERVE_ANSWER=8192`, `MIN_REASONING=256`, `MAX_REASONING=24576`, `min_answer=512`, no tools,
  no fixed completion ceiling (`MAX_COMPLETION=None`), client sends no `max_tokens` or
  `reasoning_budget_tokens` — the qualification-only guard supplies both. This is the verified
  2026-12-06/07 policy, not a new allocator and not a fixed 16384 ceiling. The existing guard
  post-allocation context-safety clamp (`wire_max_tokens = min(allocated_max, ctx - int(prompt*1.05) - 512)`)
  was active and its effective values are reported; pre-clamp and wire values are in the result JSON.
- **Exact tokenized context usage:** counted before execution via existing QwenGuard counting:
  GPU1 llama.cpp `POST /v1/chat/completions/input_tokens`; GPU0 Basalt `/apply-template` +
  `/tokenize` with the existing +2 template slack (reported prompt token delta −2 on GPU0, 0 on
  GPU1). Adapted prompts: GPU0 542–2934 tokens at ctx 131072; GPU1 541–2933 tokens at ctx 262144.
  All 26 tasks on both lanes allocated `reasoning_budget_tokens=24576`; pre-clamp `max_tokens`
  was the remaining context, effective wire `max_tokens` 127480–129991 (GPU0) and
  258553–261064 (GPU1), effective answer space 102904–105415 (GPU0) and 233977–236488 (GPU1).
- **Wire verification.** One non-scored preflight probe per lane through the qualification path
  confirmed actual forwarded bodies contain `model`, `temperature=0`, `seed`, `messages`,
  `reasoning_budget_tokens=24576`, and the prepared effective `max_tokens`; response
  `finish_reason=stop`, `X-QG-Incomplete=false`, counts matched (prompt_tokens 26 vs guard count
  28 on GPU0 due the existing +2 slack; 27 vs 27 on GPU1).  All 52 task requests also matched
  their prepared wire payloads and per-task prompt hashes (`wire_verification_all_ok=true`,
  `wire_records=26` per lane). Durable preflight evidence:
  `/home/joe/.local/state/ofeb100/qualification-corrected-1215/preflight.json`
  (sha256 `bbe6ec55…`), prepare table `…/prepare.json` (sha256 `b4e92956…`).
- **Prompt adaptation (qualification-only, recorded).** 7 of the 26 frozen prompts contained
  an explicit 8192-token instruction; only the budget wording was replaced in the request
  prompt — requirements, references, graders, seeds and timeouts were untouched; the other 19
  prompts were byte-identical:
  - q07: `an 8192-token completion budget` → `a protocol-allocated completion budget`
  - q09: `Budget 8192 tokens,` → `Budget: protocol-allocated completion tokens,`
  - q11: `an 8192-token budget` → `a protocol-allocated completion budget`
  - q12: `Budget 8192 tokens,` → `Budget: protocol-allocated completion tokens,`
  - q16: `Risk-critical, 8192 tokens,` → `Risk-critical, protocol-allocated completion tokens,`
  - q18: `Budget 8192 tokens,` → `Budget: protocol-allocated completion tokens,`
  - q19: `The code budget is 8192 tokens` → `The code budget is the protocol-allocated completion budget`
  Original/adapted prompt sha256 hashes and exact replacements are in the result JSON
  `prompt_adaptation`. Frozen 26 task-tree hashes verified unchanged before and after
  (`frozen_unchanged=true`); `FROZEN-SUBSET.json` unchanged (sha256 `d48e845e…`).
- **Model-specific settings preserved/disclosed.** Both requests use `temperature=0`, the task
  seed, one attempt, no tools, no feedback, no retry, concurrency 3 per lane. GPU0
  `qwen4-35b-a3b` is Basalt 0.7.1 NVFP4, ctx 131072, `n_predict=-1`, no per-request effort
  field from the driver; Basalt interprets the supplied 24576 reasoning budget as its high
  effort/cap. GPU1 `gsq-iq3s-candidate` is llama.cpp `b1-72a780e`, GSQ IQ3_S, ctx 262144 and
  launch-pinned `--reasoning-effort xhigh` (MTP draft depth 2), receiving the same 24576 budget.
  The difference is disclosed; no lane setting was altered.

## 2. Results

All 26 tasks completed on both lanes with `finish_reason=stop`, zero artifacts, zero execution
errors and zero incomplete responses under the recorded definition (no length/content-filter,
no empty output, no non-false `X-QG-Incomplete`).  All 52 task wire payloads matched prepared
allocation (`wire_verification_all_ok=true`). Both lanes ran concurrently; overall wall
**1174.13 s (19.6 min)**.

| Metric | GPU0 `qwen4-35b-a3b` | GPU1 `gsq-iq3s-candidate` |
|---|---:|---:|
| Accepted / 26 | **22 (84.6%)** | **20 (76.9%)** |
| Mismatch / reject | 4 | 6 |
| Artifact / incomplete / execution error | 0 / 0 / 0 | 0 / 0 / 0 |
| Completion tokens (usage total) | 364,467 | 294,433 |
| Reasoning tokens (derived by lane `/tokenize` on `reasoning_content`) | 328,902 | 258,199 |
| Answer tokens (derived by lane `/tokenize` on `content`) | 35,511 | 36,182 |
| Tokens per accepted answer (usage total ÷ accepted) | **16,566.68** | **14,721.65** |
| Derived reasoning / answer tokens per accepted | 14,950.09 / 1,614.14 | 12,909.95 / 1,809.10 |
| Sum of task seconds | 983.342 | 3470.663 |
| Lane wall seconds | 342.719 | 1174.130 |
| Accepted answers per hour (accepted ÷ lane wall) | **231.09** | **61.32** |

Token-split note: both APIs returned total `usage.completion_tokens` only (no separate
reasoning-token usage field); message fields exposed separate `reasoning_content` and `content`.
The reasoning/answer split above is **derived** by calling each lane's own `/tokenize` on the
separated texts and is labelled derived in the JSON, not presented as usage tokens.

### Relation to the immutable historical block

Historical `QUALIFICATION.json` (sha256 `d82342bc…`) is unchanged. Corrected results are
reported separately:

- **GPU0 Basalt:** historical 17/26 → **22/26**; 5 recovered mismatches **q09, q16, q59, q71,
  q73** became passes; 0 regressions; 4 mismatches persist (**q10, q12, q23, q45**).
- **GPU1 GSQ candidate:** historical 13/26 (13 pass, q23 mismatch, 12 budget artifacts) →
  **20/26**; 7 former artifacts became passes (**q07, q13, q16, q19, q33, q59, q61**); 5 former
  artifacts are now genuine mismatches (**q12, q18, q45, q71, q73**); q23 remains mismatch;
  **artifact count 12 → 0**; 0 regressions; historical 13 passes all remain passes.
- Across both configurations the corrected protocol increased accepted tasks from 30/52 to
  **42/52**; all 12 previously budget-exhausted GSQ tasks now emitted answers (7 accepted, 5
  genuine incorrect answers). No historical result was overwritten or merged.

Remaining mismatches (actual wrong answers, all `finish_reason=stop`, completion well below the
effective total allocation):

- GPU0: q10 (2/66 failed, `resolved_conflict`); q12 (24/36 failed, `mixed_fades` /
  `boundary_gap_and_replay`); q23 (2/54, `missing_origin`); q45 (4/16,
  `insufficient_intervals` / `conflicting_duplicate_abstains`).
- GPU1: q12 (22/36, `mixed_fades` / `boundary_horizon`); q18 (28/34,
  `long_partial_target` / `short_cap_and_timeout`); q23 (2/54, `missing_origin`); q45 (4/16,
  `insufficient_intervals` / `conflicting_duplicate_abstains`); q71 (2/116,
  `opening_short_add`); q73 (18/32, `exact_30_clustered` / `dispersed`).

Budget evidence against an arbitrary 16384 ceiling: completion usage exceeded 8192 on 14 GPU0
and 13 GPU1 tasks, exceeded 16384 on **11 GPU0 and 7 GPU1 tasks**, and exceeded 24576 on 9 GPU0
and 3 GPU1 tasks (max 28,070 and 27,856). Several tasks used the full 24576 reasoning budget
and still produced accepted answers. A fixed 16384 total budget would truncate tasks that
succeeded under the verified policy; the observed behavior supports the recovered
context-aware policy rather than a 16384 substitution.

## 3. Evidence / artifacts

- Raw per-task results, prompt adaptation, exact allocations, wire verification and runtime
  snapshots: `tools/campaign/ofeb100/QUALIFICATION-CORRECTED-1215.json`
  (sha256 `77ee4e1f…`, 2.51 MB).
- Executed driver: `tools/campaign/ofeb100/qualify_corrected_1215.py`
  (executed sha256 `aa06235e…`; also saved at
  `/home/joe/.local/state/ofeb100/qualification-corrected-1215/qualify_corrected_1215.executed.py`).
- State evidence directory: `/home/joe/.local/state/ofeb100/qualification-corrected-1215/`
  (`prepare.json`, `preflight.json`, `run.log`, `metrics-gpu*.jsonl`, `wire-gpu*.jsonl`,
  per-task grader work dirs).
- Production guards remain the same processes (PIDs 229103/229105); their 65536 fixed
  completion ceiling vs the README remains recorded for deferred review and was not
  investigated or modified under this authorization.

## 4. Scope / limitations

This is a single-attempt, temperature-0, 26-task qualification comparison, not production
qualification or independent acceptance. No statistical generalization beyond the frozen subset
is claimed. The two lanes intentionally keep their approved model-specific settings; their
context windows, tokenizer counts and launch reasoning settings differ as disclosed. No
additional budget sweeps, retries, downloads, production changes, holdout access or frontier
calls were made.
