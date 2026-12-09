# Claude design review — 2026-12-09 (directive 7fef38b5cb65985d)

Scope: TESTING_BOOK B and K11, directive, exp-31..35, bench_arm.py. Section M is not in this checkout (PR #63 unmerged), so corrected-suite numbers are taken from the task statement, not verified.

## 1. Confounds

- **Wrong control in exp-32/34/35.** Each spec names the control as M12 exp-01 (foundation 8f6eca99). Each runs on the patched foundation (4177fa74). exp-32 therefore changes head and adapter together, while its note claims "the adapter is the only variable". The valid control for 32, 34 and 35 is exp-31. exp-31 is the anchor for everything and has to run first.
- **v4 is only comparable to a v3 run on the same head.** The adapters exclude `mtp.*`, so the adapter shifts trunk hidden states under an unchanged head. Acceptance differences between 31 and 32 are therefore an adapter×head interaction, not "head quality".
- **exp-31's "acceptance ≥17/24" gate is noise-level.** Speculative verification preserves the target distribution. A head swap can change throughput but should not change correctness except through RNG path divergence. Do not read a 17/24 vs 15/24 difference as head mis-targeting.
- **34/35 are underpowered and unpaired.** They have 12 attempts each and a 9/12 bar (75%), against a control of 17/24 (71%). The control is n=24, so compare against its rep0–1 rows with the same seeds (1234+rp), not a scaled 17/24. Raw v3 s0.5 is not the fused s0.5 (16/24), because K2 says they are different source adapters.
- **Same-task noise is already visible.** Control ENG06 went 2/4 pre-correction and 1/4 corrected. Treat |Δ| ≤ 1/4 on a single task as zero.
- **Parallel lanes.** GPU0 Basalt load, host memory and swap (K5) and PCIe placement (K10, 4–9% unresolved) are uncontrolled for t/s. The specs and bench record none of them.

## 2. ENG06 isolation matrix

Factors: scale {0, 1.0}, effort {high, xhigh}, budget {B0 = the suite's current max_tokens, 2·B0}. Use the same ENG06 seeds in every cell: n=8, seeds 1234–1241.

- **Measured:** (s0, xhigh, B0) 1/4 corrected and 2/4 earlier. (s1.0, xhigh, B0) 0/4. (s0, high, B0) 1/4, base arm, pre-correction. All are n=4, so extend them with seeds 1238–1241. Check that the grader pin is unchanged before pooling.
- **Must run:** (s1.0, high, B0), and all four B1 cells. That is 5 new cells × 8 plus 3 extensions × 4, about 52 attempts.
- **Zero-restart option:** llama-server's `/lora-adapters` can set scale per load. Effort and budget are per-request, so one 90 s load could cover the whole matrix. Verify first that hot-set scale 1.0 gives identical greedy output to launch scale 1.0. Even with restarts, 90 s is negligible next to ENG06 generation time, so n is the real constraint.
- **Free first step:** read `finish_reason` on the existing s1.0 failures. If they are `stop`, budget is already ruled out.
- Record finish_reason and measured completion tokens per attempt. Do not use estimated reasoning tokens.

Result patterns:
- **Adapter:** s1.0 < s0 at every effort and budget. Follow with s0.5 and s0.75 for dose-response.
- **Effort:** the high→xhigh gain is the same at s0 and s1.0.
- **Budget:** failures are `length` at B0 and recover at 2·B0. v3 uses fewer tokens, so this is the least likely.
- **Interaction:** the s1.0 deficit appears in only one effort or budget row.

## 3. exp-33

- Against exp-32 it is a clean depth comparison for v4: same head, adapter and everything else.
- It cannot be called an MTP-depth result in general. Whether depth 3 helps because of v4, the new head, or depth itself needs v3 at n-max 3. Run it as a bench-only arm (`--no-suite`), which costs about one load plus a few minutes.
- Raw `draft_n_accepted/draft_n` falls mechanically with depth, because position 3 accepts less. Compare tokens per verify step and decode t/s, not the rate.
- The spec's `control` field should say exp-32.
- Suite acceptance cannot discriminate depth, so use throughput only.

## 4. bench_arm.py risk

- Measurement is greedy (`temperature 0`, `top_k 1`) with `max_tokens=512` at xhigh. Every sample is the first 512 tokens of a thinking trace, which is low-entropy restatement at near-zero context depth.
- Acceptance and t/s measured this way will overstate sustained-reasoning acceptance. That is the regime that matters for exp-33, and the greedy outputs differ per adapter, so content differences leak into acceptance.
- Only 6 runs from 3 prompts feed the medians, and no dispersion is reported, so the 4–9% effects K10 left unresolved cannot be resolved here.
- Fix: capture `timings` from the suite rows themselves, which run at temp 1.0 and long context, if `run_task` keeps them. Report per-run spread and discard the first request.
- Errored runs are silently dropped from the sums, and `or 0` hides a missing `draft_n` field.
