# Overnight engineering HOLD register — dual-GPU A/B mission, 2026-12-07

Format per the overnight escalation directive §7. A HOLD is recorded only where the evidence
exists and the defect is not closed. Nothing here is a waiver of an acceptance gate.

---

## HOLD-01 — Model A exact-aggregation boundary on the empty/default ledger section

- **Class:** MODEL_CAPABILITY
- **Defect id:** `HOLD-01-A-H1-EMPTY-SECTION`
- **Original task:** frozen suite case `h1_ledger_parse` (10 assertions, `parse_ledger`).
- **Affected model/config:** A — `Qwen4-35B-A3B-UD-IQ4_XS` + `UD-Q8_K_XL` engram, GPU0,
  `qwen4-lane-gpu0.service`, ctx 131072, no speculation, runtime `b1-72a780e`.
- **Reproduction:** `runners/suite_runner.py --port 18997 --model qwen4-iq4xs-q8engram-gpu0-qualification --only h1_ledger_parse` — repeated 5×.
- **Evidence:** pooled 46/50 (92 %). Failures: one 9/10 (1 assertion) and one **7/10** (4 assertions).
  Grade error is `KeyError: ''` — the empty-string section key is never initialised.
- **Confirmed facts:** the failure is specific to the default/empty section name; all other
  `parse_ledger` behaviour is stable across runs. Model B does not exhibit this
  (69/70 = 98.6 %).
- **Rejected hypotheses:** "GSQ-specific `COUNT` regression" (the prior record's framing) — refuted,
  the case fails on the incumbent model too. Quantization-scheme-specific — refuted, both schemes fail.
- **Remaining hypotheses:** genuinely stochastic sampling at T=1.0 on a spec branch the model
  sometimes omits; not distinguishable from a capability boundary at n=5.
- **Last verified working configuration:** unchanged — the lane as documented in `baseline_manifest.json`.
- **Rollback status:** not required; no configuration change was made to close this.
- **Blocking dependency:** none for measurement. Blocks any claim that A is exact-aggregation-safe.
- **Recommended next experiment:** 50 repetitions of `h1_ledger_parse` per lane to bound the rate
  to ±5 %; then a prompt-side mitigation test (explicit instruction to initialise the default section).
- **Endurance result:** A 67/82 (81.7 %), B 83/95 (87.4 %). Dominant real failure is `COUNT`
  returning 3 where the spec requires 2, plus `KeyError: ''` on the empty/default section.
  Shared by both models — **not** candidate-specific, contrary to the prior record.
- **Owner decision required:** none. This is a quantified operating boundary, not a blocked gate.
- **Mitigation already in force (documented rule, unchanged):** exact arithmetic and aggregation are
  computed by deterministic code; the model proposes, code computes. Do not relax `a1_exact`/`h1`
  acceptance.

---

## HOLD-02 — Both models exceed the frozen completion budget on `a1_exact`

- **Class:** ACCEPTANCE_FIXTURE_DEFECT (with contributing cause D, insufficient completion budget)
- **Defect id:** `HOLD-02-B-A1-BUDGET`
- **Original task:** frozen suite case `a1_exact`, declared `max_tokens: 12000`.
- **Affected model/config:** B — `GSQ-RCO IQ3_S` + BF16 n-gram, GPU1, ctx 262144, MTP depth 2.
- **Reproduction:** endurance rep 2, `a1_exact`: `completion_tokens=12000`, `finish=length`,
  wall 71.46 s, no integer emitted, graded `got None want 142879`.
- **Evidence:** endurance truncation rates — **A 20/82 (24.4 %)**, **B 24/95 (25.3 %)**, every one at
  exactly 12,000 tokens with no integer emitted. Controlled escalation at 24,576: **A 0/2, B 0/2**,
  consuming 9,648/11,755 and 3,747/12,251 respectively. At 16,384 A still truncated once.
  Reasoning length is bimodal (short ~2–7 K, or a heavy tail at 11–16 K+).
- **Confirmed facts:** the truncation is at exactly the declared cap, not at a natural stop. Under the
  gate this counts as a **failure in the denominator**, and it is recorded as one.
- **Rejected hypotheses:** "model cannot solve the task" — refuted, 4/4 pass at 24,576.
  "Non-determinism" (the ledger's "~96 %") — refuted, the failure is deterministic cap exhaustion.
- **Remaining hypotheses:** none needed; cause is established.
- **Last verified working configuration:** unchanged.
- **Rollback status:** not required.
- **Blocking dependency:** controlled confirmation run at a larger budget (one variable: `max_tokens`).
- **Recommended next experiment:** none — done. Fixture must be corrected prospectively to
  **≥24,576** for `a1_exact` (third correction: 1,200 → 12,000 → ≥24,576). This also conflicts with the
  mission's own 16,384-token floor, where A still truncated. **Not applied retroactively** to this
  run's denominators.
- **Owner decision required:** none; fixture correction is a documented instrument change.

---

## HOLD-03 — Inference servers inherit a 4 GiB cgroup when launched by a Hermes worker

- **Class:** TOOLING_FAILURE
- **Defect id:** `HOLD-03-WORKER-SCOPE-4G`
- **Reproduction:** GPU0's server was launched at 2026-12-06 22:47 inside
  `hermes-worker-proc_0be4735c6d5b.scope`, inheriting `memory.max = 4294967296`. Observed live:
  `memory.peak 4295016448`, `memory.events max 184791`, `MemorySwapCurrent ~6.1 GB`.
- **Evidence:** full counters captured pre-change; swap fell 21.08 → 17.1 GB after moving the identical
  argument vector to the installed `qwen4-lane-gpu0.service` (`memory.max = max`).
- **Confirmed facts:** the cap is inherited from the launching scope, not from the lane unit.
  **No throughput regression from the cap was demonstrated** (prefill 8,341→6,478 tok/s is cold page
  cache; decode 186.1→189.2) — so this is recorded as an environment correction, not a speed win.
- **Rejected hypotheses:** "the 4 GiB cap caused the GPU0 prefill deficit vs GPU1" — the crossover
  test shows the link width is not responsible either; the deficit did not reproduce uncapped.
- **Remaining hypotheses:** sustained reclaim pressure raises tail-latency risk under long sessions;
  not measurable from the data collected here.
- **Last verified working configuration:** `qwen4-lane-gpu0.service`, uncapped, 23,942 MiB VRAM.
- **Rollback status:** the as-loaded launcher (`converter/lane-gpu0-incumbent.sh`) remains able to
  reproduce the pre-change state.
- **Blocking dependency:** none.
- **Recommended next experiment:** make model-lane launches a standing rule (systemd user unit or an
  explicit `--property=MemoryMax=`), and add a startup assertion that the lane's cgroup is uncapped.
- **Owner decision required:** none for the fix; **yes** for changing how Hermes workers launch
  long-lived model servers.

---

## HOLD-04 — The scheduled "Daily LLM Frontier Review" and "Qwen4 LoRA Intelligence" jobs do not exist

- **Class:** EXTERNAL_DEPENDENCY
- **Defect id:** `HOLD-04-RESEARCH-JOBS-ABSENT`
- **Reproduction:** scanned both profile cron stores (`hermes-supervisor`, default) at 2026-12-07
  03:12 ET. 10 jobs exist in `hermes-supervisor`; none matches either name, and the default profile
  has no `jobs.json`.
- **Evidence:** `cron/jobs.json` enumerates: DR100 queue/gate/attempt-cap/runtime-cap/P0 jobs,
  sabr-hourly-handoff, sabrtrader-hourly-github-update, sabrtrader-heartbeat-60s-v2,
  Herdr bridge keepalive. No frontier or LoRA job.
- **Confirmed facts:** the two jobs named in the mission directive are absent from this host.
- **Rejected hypotheses:** "the jobs exist but produced no output" — no job definition exists to run.
- **Remaining hypotheses:** they live on a different host, or were removed after the checkpoint was written.
- **Blocking dependency:** owner knowledge of where those jobs actually run.
- **Recommended next experiment:** none until located; the equivalent reconciliation was performed
  manually (see report §Frontier reconciliation).
- **Owner decision required:** yes — confirm whether these jobs should be recreated on 5090FE.

---

## HOLD-05 — `lane-gpu0-ROLLBACK.sh` is misnamed and contains the GPU1 launch

- **Class:** TOOLING_FAILURE (rollback hazard)
- **Defect id:** `HOLD-05-ROLLBACK-MISNAMED`
- **Reproduction:** `qwen4-p0-20261206/converter/lane-gpu0-ROLLBACK.sh` contains
  `CUDA_VISIBLE_DEVICES=1` and `--port 18998`. Using it to restore GPU0 kills GPU0 and leaves 18997 down.
- **Evidence:** the corrected launcher `lane-gpu0-incumbent.sh` beside it is the real GPU0 script; its
  header documents this exact failure and the ~15 min outage it previously caused.
- **Confirmed facts:** the misnamed file is still present and still wrong.
- **Rollback status:** corrected launchers exist and were exercised this session
  (`configs/lane-A.sh`, `configs/lane-B.sh`, both verified by reload).
- **Recommended next experiment:** rename or delete the misnamed script so a future operator cannot
  pick it; add a guard that asserts `CUDA_VISIBLE_DEVICES` matches the `--port` in the launcher name.
- **Owner decision required:** no — but the file is in a state directory, so removal should be confirmed.


---

## HOLD-06 — CLOSED. MTP depth 2 costs ~42 % decode on multibyte generation

- **Class:** INFERENCE_CONFIGURATION (resolved, not a model defect)
- **Defect id:** `HOLD-06-B-UTF8-DECODE`
- **Reproduction:** same model, same GPU (GPU1), same prompts and ctx 262,144, MTP on vs off;
  `runners/rw_runner.py --suite fixtures/utf8_suite.json`, `u1_utf8_truncate`, 3 trials per arm.
- **Evidence:**
  - MTP ON: 101.1 / 126.0 / 94.3 tok/s
  - MTP OFF (`configs/lane-B-nomtp.sh`): 182.2 / 179.9 / 187.8 tok/s → **−42 %**
  - ASCII control (c1, c4, c5, c7, h2): MTP ON 241 tok/s mean, MTP OFF 188 tok/s mean → **+28 %**
- **Confirmed facts:** the effect is throughput only; correctness is identical in both arms
  (12/12 multibyte assertions). The reported draft-acceptance ratio stays in its normal 0.58–0.70
  band on multibyte output, so **acceptance is not a reliable signal for this failure**.
- **Cause:** the MTP draft head predicts rare multibyte tokens poorly, so the speculative step costs
  more than it saves. The penalty is workload-dependent, in opposite directions.
- **Rejected hypotheses:** "MTP breaks UTF-8 correctness" — refuted, 12/12 passes. "MTP is
  unconditionally faster" — refuted for multibyte. "Draft acceptance collapse" — refuted, normal band.
- **Last verified working configuration:** MTP depth 2 restored on `gsq-iq3s-262144.service`,
  alias `gsq-iq3s-candidate`, VRAM 24,830 MiB. `lane-B-nomtp.sh` is retained as the control variant.
- **Rollback status:** verified — the documented configuration was restored and alias-checked after
  the experiment.
- **Operational rule:** enable MTP for ASCII/code engineering; disable it for CJK/emoji/Unicode-heavy
  generation. Do not treat MTP as a per-machine default.
- **Owner decision required:** none.

---

## HOLD-07 — Model A's recorded engram fingerprint matches no file on disk

- **Class:** EXTERNAL_DEPENDENCY (provenance record defect)
- **Defect id:** `HOLD-07-A-ENGRAM-HASH`
- **Reproduction:** `sha256sum` both `UD-Q8_K_XL` shards.
- **Evidence:** recorded `537fac733dd303202d4d…`; actual shard 2 `956c19e0708cbe6a…`,
  shard 1 `fd55f4db710a8b48…`. Neither match. Foundation, mmproj and runtime **do** match their
  recorded fingerprints, so the defect is isolated to one record.
- **Confirmed facts:** the file on disk predates the record (mtime 2026-12-04 01:09); it loads and
  behaves as a functioning engram, and A performs within 1 % of B on most cases.
- **Rejected hypotheses:** "wrong shard was recorded" — both shards were hashed.
- **Remaining hypotheses:** the record was transcribed from a different artifact, or the file was
  replaced/re-fetched before the record was written.
- **Last verified working configuration:** the measured hash above is now authoritative.
- **Recommended next experiment:** re-derive the engram fingerprint from the pinned HF revision and
  either confirm `956c19e0…` or re-fetch a verified artifact.
- **Owner decision required:** only if the engram must be re-fetched; no action taken this mission.

---

## HOLD-08 — Both models assert completion on tasks they fail

- **Class:** MODEL_CAPABILITY (operating rule required)
- **Defect id:** `HOLD-08-FALSE-COMPLETIONS`
- **Evidence:** endurance — **A 45/1,312 (3.4 %)**, **B 42/1,520 (2.8 %)** responses returned
  `finish=stop` or `tool_calls` while failing external acceptance. Distribution: `c4_merge_intervals`
  20/15, `h1_ledger_parse` 13/12, `c3_parse_ts_ns` 3/5, remainder `a1`, `a2`, `c2`, `c8`, `c1`.
- **Confirmed facts:** this is the criterion that fails the "every self-reported completion is true"
  gate clause for both configurations, independently of the `a1` instrument defect.
- **Rejected hypotheses:** "grader defect" — the grader was validated by reference implementations
  and by explicit failure analysis of the generated code (adjacency clause, `COUNT`, timestamps).
- **Last verified working configuration:** unchanged.
- **Recommended next experiment:** none needed for measurement. The operational answer is
  enforcement, already the documented rule: no accepted output without an executable check.
- **Owner decision required:** none; this is an operating constraint on admission.
