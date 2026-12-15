# OFEB-100 completion-ceiling reconciliation — 2026-12-15

Status: **reconciled by inspection; no benchmark run, no task/grader change, no production
change.** This report answers the governing 8192-token question before any further qualification.

## 1. Finding

The 8192 ceiling is **not** imposed by Hermes, QwenGuard, llama.cpp defaults or the chat
template. It is introduced by the OFEB-100 benchmark contract and carried into the request body by
the qualification driver:

- Every current OFEB task sets `max_tokens: 8192` (99/99 `task.json` files; 13 prompts also state
  an 8192-token completion/candidate budget: q01, q05, q06, q07, q09, q11, q12, q14, q16, q17, q18,
  q19, q24).
- The authoring contract fixed it on 2026-12-12: `STAGE1-BRIEF.md` at `bff05bd` (2026-12-12
  19:40:10 -0500) sets `max_tokens: 8192` in the task template and says “`max_tokens` 8192 for code
  assignments, 4096 for document assignments”; q07's initial tree (`1cafcdb`, 2026-12-12 19:49:13
  -0500) already contains `"max_tokens": 8192`. `validate_assignment.py:87` restricts the field to
  `{4096, 8192, 12288}`.
- The qualification driver `tools/campaign/ofeb100/qualify.py` at `a8479c2` (byte-identical to the
  supervisor copy `ofeb100-qualify.py`) posts:
  `{"model", "temperature": 0, "seed", "max_tokens": int(task.json["max_tokens"]), "messages"}`
  (`post()` lines 28–32, `one()` lines 74–77). It sends no `reasoning_budget_tokens`, no
  `chat_template_kwargs`, no tools, and no Hermes wrapper.

The result is the exact failure class already documented on 2026-12-06: `max_tokens` caps **total**
generation (thinking included). The GPU1 server `:18999` runs `--reasoning-effort xhigh` with no
reasoning-budget cap (`/props` default `max_tokens=-1`, `n_predict=-1`; the chat template accepts
`reasoning_effort` in `xhigh/high/low/off` and has no `reasoning_budget` default). On the direct
endpoint the model therefore spends the entire 8192 total on reasoning and returns
`finish_reason=length`, 8192/8192 completion tokens, zero content and no fenced block.

The current extension measured **two serving paths**, both on the same frozen 26-task subset:

| Run | Endpoint recorded | What happened |
|---|---|---|
| Base 7-task block (2026-12-14 00:30) | guard ports `127.0.0.1:19097` / `:19098` | Guard forwards to `:19297` / `:18999`. With client `max_tokens=8192`, current guard allocator preserves the 7936-token answer reserve and clamps reasoning to **256** (`reasoning_ceiling = 8192 - 7936`); GPU1 metrics record exactly `max_tokens_in=8192, requested_reasoning=null -> action=clamp, reasoning_budget=256, max_tokens=8192, answer_space=7936`. |
| Extension 26-task block | direct `http://127.0.0.1:19297` (Basalt) and `http://127.0.0.1:18999` (GSQ) | Guard bypassed; no reasoning budget sent; direct `:18999` uses xhigh default and spends the whole 8192 total in reasoning. |

Thus `max_tokens=8192` is incompatible with the verified policy on **either** path: through the
current guard it forces an artificial 256-token reasoning cap; bypassing the guard it leaves no
answer space and produces `length`/empty-content artifacts. The extension took the second path.

## 2. Previously verified December 6–7 configuration (recovered receipts)

### GitHub receipts (`Helminiak/LLM-Setup#36`)

- **#issuecomment-7458389449** (2026-12-06T13:43:03Z, “Qwen4 P0 re-baseline — measured
  2026-12-06”): captured the actual Hermes→llama-server wire body. Pre-change:
  `reasoning_budget_tokens: 2048`, `max_tokens: null`, `reasoning_effort: "high"`,
  `preserve_thinking: true`, `stream: true`, tools present. Premise correction: there was **no
  completion-token cap** (`n_predict -1`); the only cap was reasoning 2048. Changed both
  `qwen4-worker-gpu0/gpu1` profiles to `reasoning_budget_tokens: 16384` and `max_turns: 120`
  (backups `config.yaml.bak-p0-20261206T084204Z`, which still contains `reasoning_budget_tokens:
  2048`). Verified on the wire post-change: `reasoning_budget_tokens: 16384`, `max_tokens: null`.
- **#issuecomment-7458868006** (14:17:35Z): exact-answer sweep: 2048 → 11/16; 16384 → 16/16;
  uncapped → 7/8 (runaway 173,313 reasoning chars). Adopted 16384 as bounded headroom, explicitly
  not “remove the cap” and not an accuracy optimum.
- **#issuecomment-7459157730** (14:37:58Z): correction and Codex assessment — “`max_tokens` caps
  *total* generation, thinking included”; `max_tokens=2048` probe returned `finish=length`,
  `completion_tokens=2048`, empty content. 16384 “promising tested setting on a small ledger, not a
  proven optimum”. Planning note at that time still assumed a 32768 `max_tokens` ceiling.
- **#issuecomment-7459195495** (14:40:40Z): QwenGuard max_tokens demonstration — a real request
  truncated at `max_tokens=64` with zero content because thinking consumed the whole budget.
- **#issuecomment-7460421501** (16:05:26Z): independent Claude revalidation; 16384 arm 16/16 in
  both evaluations; confirms the guard/README drift corrections.
- **#issuecomment-7497658662** (2026-12-07T22:08:07Z, HERMES_EXEC_RECEIPT): DIV-01 — guard
  overwrote `reasoning_budget_tokens` and bounded it by `MAX_REASONING=16384`; 4,633 proxied
  requests with 141 pinned exactly at 16384. Fixed in PR #45 (client budget honoured up to window
  ceiling; 24576 default only for unbudgeted requests), not applied to running guards mid-interval.

### Historical Hermes session and local commit

Session `local-181e79090029f4ca67b83d3561ba3365f360040ab82aee772071c74e1d40dc43`
(2026-12-06 08:23 → 2026-12-07 02:25, 3,652 messages) in the supervisor `state.db`:

- Message **100894** (08:34:49): wire body `max_tokens: null`, `reasoning_budget_tokens: 2048`,
  `reasoning_effort: "high"`, `preserve_thinking: true`.
- Messages **100977/100985** (08:42:07/08:42:29): profile changed to 16384 / 120 turns; post-fix wire
  capture confirms `reasoning_budget_tokens: 16384`.
- Message **100803**: probe `max_tokens=2048` → `finish=length`, `comp_toks=2048`, zero content;
  uncapped control `finish=stop`, 20,549 tokens.
- Message **100862**: live traffic baseline max completion 42,244 tokens, all turns `finish=stop`.
- Local commit `f06426858c3189774654a7b0d38ee9c7041fe509` in
  `/home/joe/.local/state/inference-research/qwen4-p0-20261206` (2026-12-06 11:06:22 -0500,
  “fix(qwenguard): remove the 32768 completion ceiling that would truncate live turns”):
  telemetry showed 1,252 live API calls, max completion 42,244 tokens, 2 calls above 32,768.
  Removed fixed ceiling: `max_tokens` defaults to the remaining window; client-supplied max_tokens
  is clamped down, never raised; `MAX_COMPLETION` remains only an explicit env override; 23 e2e +
  26 unit assertions pass.

### Hindsight (`eng` bank)

Recovered observations corroborate the primary receipts: 2026-12-05/06 lesson that Qwen4 at high
reasoning routinely spends 45k–66k reasoning chars, `max_tokens=4096` degrades quality and a hard
case needed 32768, so agent configs need ≥16K completion; the 2026-12-06 P0 correction; 2026-12-07
DIV-01 (PR #45; 24576 only for unbudgeted); and 2026-12-07 GSQ candidate run with
`REASON_EFFORT=xhigh`, `MAX_TOKENS_OVERRIDE=16384`, `OMIT_REASONING_BUDGET=1`. A separate 2026-12-07
v2d qualification used `REASON_BUDGET_ARITH/HARD=8192` with `ENGINEERING_MAX_TOKENS=20000`, showing
that reasoning budget and total completion budget were already distinct knobs.

### Frozen GSQ baseline / candidate receipts in the repo

- `configs/baselines/BASE-GSQ-001/README.md:28-29`: reasoning `xhigh`, **no artificial cap**;
  completion **16384 floor, 24576 for demanding tasks, higher when the window permits**.
- `configs/baselines/BASE-GSQ-001/manifest.json:185-188,195-200`: completion budget floor 16384 /
  demanding 24576 / “higher when required and context permits; no fixed ceiling below the remaining
  window”; artificial reasoning cap intended disabled; effective at freeze was ceilinged to 16384
  reasoning by QwenGuard for unbudgeted requests, fixed in PR #45 (client budgets honoured to
  window ceiling, 24576 unbudgeted default).
- `results/candidates-2026-12-07-gsq-iq3s/README.md:65-67`: GSQ candidate qualification:
  `reasoning_effort xhigh`, **`reasoning_budget_tokens` not sent** (no artificial cap),
  `max_tokens 16384`; matched A/B 16/17 vs 17/17 under “same tasks, ctx, sampling, effort,
  completion budget”.

**Why the current benchmark differs:** OFEB-100 was authored five days later (2026-12-12) with a
new blanket 8192 total cap and task prompts that repeat it. Nothing reconciled that authoring
contract with the December 6–7 correction; the old premise (“a fixed max_tokens value is harmless”)
was re-introduced at the task layer. This is a repeat of the known total-generation starvation
defect, not a new model failure.

## 3. Do not assume 16384 is the fix

16384 is not a universal replacement for 8192. In the recovered configuration it appears in two
different roles: (a) the Hermes worker `reasoning_budget_tokens` setting (a reasoning cap while
total `max_tokens` was `null`/unbounded); and (b) the Dec-7 GSQ candidate’s tested total completion
budget, with the baseline calling 16384 a **floor** and 24576 the demanding-task level, higher when
the window permits. A fixed 16384 total budget still cannot satisfy the verified pair
`reasoning=16384 + answer reserve=8192` (that needs at least 24576 total), and live completions are
known up to 42,244 tokens. The correct recovered policy is:

- `reasoning_budget` is explicit or policy-defaulted (16384 for the Qwen4 worker profiles, 24576
  for unbudgeted through the guard), honoured up to the window ceiling;
- `max_tokens` is total generation and must be sized as **reasoning + answer/tool reserve**, up to
  the remaining window — not a fixed small cap;
- client-supplied `max_tokens` is respected, clamped only downward to the window, never raised.

Any change to OFEB budgets must be an owner-approved policy decision, applied without silently
altering the frozen task contract or merging with the existing first-attempt results.

## 4. Production impact

The 8192 restriction affects **only OFEB qualification runs** that use `task.json` `max_tokens` /
the benchmark prompts. It does not affect production workers:

- Supervisor/delegation is on `nous/deepseek-v4.1-flash-1214` (config `model.default`, provider
  `nous`; `fallback_providers: []`; agent `reasoning_effort: medium`). Auxiliary title generation
  uses local Basalt `:19097` with `enable_thinking: false`; background review is 1017 and disabled.
- Current local worker profiles use QwenGuard ports `19097`/`19098` (`qwen4-worker-gpu0`,
  `gsq-worker-gpu1`, `basalt-worker-gpu0`, `q35-worker-gpu1`); `qwen4-worker-gpu0`/`gsq-worker-gpu1`
  send explicit `reasoning_budget_tokens: 16384` and no `max_tokens`; Basalt/q35 workers send
  `reasoning_effort: medium` and no `max_tokens`. None sends 8192.
- Running QwenGuard processes (PID 229103/229105, started 2026-12-12 09:34:33 EST, code from
  `/home/joe/engines/llmsetup-main`, HEAD `8718ace`, working `qwenguard.py` sha256
  `e2a84bb5…`, `alloc.py` sha256 `1a0eb085…`; no `QG_MAX_*` env overrides) use `MAX_REASONING`
  24576 and `MAX_COMPLETION` 65536 (`qwenguard.py:86-87`, added by commit `5fa5c4a` on Dec 9). For
  unbudgeted requests the guard therefore allocates up to 65536 total, not 8192; explicit client
  `reasoning_budget_tokens: 16384` is honoured up to the window.
- **Separate residual note:** the running guard’s `MAX_COMPLETION=65536` is a fixed ceiling while
  `tools/qwenguard/README.md` still says “There is **no fixed completion ceiling**”. Largest
  measured completions are 16,306 and 42,244, both below 65,536; no production truncation is
  evidenced. This is a documentation/policy discrepancy for separate owner review, not the OFEB
  8192 defect, and no production component was touched.

## 5. Existing qualification results — preserved, and what is invalidated

`QUALIFICATION.json` is preserved unchanged. Its own recorded artifact mechanism says 12 of the
current GSQ candidate’s 26 tasks are 8192/8192 completion-token artifacts with no fenced block;
q12/q73 direct re-query returned `finish_reason=length` and zero content.

**GSQ candidate `gsq-iq3s-candidate` :18999 — 13/26 recorded**

- 12 budget-exhausted/unscored outcomes: **q07, q12, q13, q16, q18, q19, q33, q45, q59, q61, q71,
  q73** (all `verdict=artifact`, `completion_tokens=8192=max_tokens`, no fenced block). These are
  not wrong answers and must not be cited as capability failures.
- 1 genuine mismatch: **q23** (`completion_tokens=3753`, 2/54 assertions failed at
  `missing_origin`) — valid single-shot incorrect answer under the recorded conditions.
- 13 passes remain valid (including q47 at 8192/8192 and q57 at 8080/8192, both accepted by the
  grader). The apparent score 13/26 is a lower bound under an artificial total cap; ranking GSQ
  below Basalt’s 17/26 is **not supported** by this run because 12 GSQ tasks never emitted an
  answer.

**Basalt GPU0 `qwen4-35b-a3b` :19297 — 17/26 recorded**

- 9 non-passes are all actual `mismatch`/reject results with completion tokens below 8192 (q09
  7259, q10 2627, q16 7733, q23 4093, q12 8110, q45 7156, q59 7432, q71 7533, q73 7747); none is an
  empty-content artifact at the cap. q19 passed at 8192 (boundary; accepted). No artificial
  truncation evidence invalidates the recorded Basalt non-passes or passes.
- Comparability caveat already in the file: the reused 7-task block was recorded via guard
  `:19097`, while the 19 new tasks were direct `:19297`; no result was merged across different
  model ids. This serving-path difference is preserved as recorded.

**Earlier 2/7 GSQ block (`gsq-iq3s-262144`, guard :19098)**

- Not unioned with 13/26 because the model id differs. `QUALIFICATION.json` comparability records
  that the first attempt had a separate 3,000-token supervisor cap that truncated q07; uncapped
  retest (6,093 tokens) still failed with `failure=execution`. That is a different cap artifact,
  also preserved, not evidence of wrong-answer capability. Base block's q07 artifact is not to be
  conflated with the 12 current-candidate 8192 artifacts.

**OFEB engineering acceptance / frozen assets**

- The benchmark task trees, 26 frozen accepted trees (`201d7d4`), graders, references and
  independent acceptance work are not changed by this qualification budget. No benchmark was rerun;
  no worker corrective allowance, HOLD or production setting was changed.

## 6. Required next decision (no action taken)

1. **Preserve v1 reporting:** report GSQ as 13 pass / 1 genuine mismatch / 12 budget-exhausted
   inconclusive; do not present 13/26 vs 17/26 as a capability ranking and do not count artifact
   tasks as failures.
2. **If the owner authorises a recovery measurement**, it must be a separately recorded block with
   the recovered budget policy — explicit reasoning budget where used, total `max_tokens` sized
   with answer reserve / remaining window (not a fixed 16384 guess), same prompt/seed/temp/grader,
   no merge with the frozen first-attempt results. This report does not authorise or run it.
3. **For a future OFEB suite version**, remove the blanket 8192 from `STAGE1-BRIEF.md`, task
   templates, task prompts and the schema constraint; keep v1 frozen and compare only within
   identical recorded conditions.
