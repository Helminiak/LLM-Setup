# OFEB-100 common execution and acceptance

**Engineering handoff for ST-1, t_e55488f8. Independent acceptance pending. No scores authorized.**

[Scope](https://github.com/Helminiak/LLM-Setup/issues/36#issuecomment-7667150812) read 2026-12-13 17:39 and 17:52 UTC, unchanged. [Transfer](https://github.com/Helminiak/LLM-Setup/issues/36#issuecomment-7676835441) leaves ST-1 blocked and 17 cards gated. At the second read 0 tasks were eligible in this branch. The next step is independent review of this change. No board, dispatch, production or manifest state was changed.

## Evidence and inventory

Base `94d6d18396ca9953364501ad344044149d08b472` on `ofeb100/stage1`. The claims below refer to that checkout, before any packet or branch integration.

| Graders | Before | Delivery |
| --- | --- | --- |
| q21, q22, q25, q26, q27, q28, q31, q32, q35, q36, q37, q38, q39, q40 | 14 direct candidate imports in the grader | Isolated. Five existing oracle functions and nine existing fixture-keyed maps retained. |
| q29, q30, q33, q34 | 4 workers loaded the answers, made comparisons and could exit successfully without returning data | Only the trusted parent loads case keys and checks results. |
| q23, q24 | Already rejected empty exits. Ignored the first return. | Migrated for both-call checking and filesystem isolation. |
| q01–q20 | Separate Stage 1 execution paths, including fresh processes per case and second-only checks | Unchanged, unavailable to the new scoring path. Migrate after review. |
| q41–q100 | Outside the 40-grader base | No claim about live authoring packets. Require migration and independent acceptance. |

The ST-1 packet named **16** unconditionally and made q27 and q28 conditional. Both still imported directly. The [18 observed exit bypasses](https://github.com/Helminiak/LLM-Setup/issues/36#issuecomment-7675706816) are exactly the first two rows. **17** deferred cards are that same set less separately blocked q34. The two additional second-only migrations bring coverage to 20. Preserve any newer q23, q24 or q34 case work when reconciling packets.

Recovered locally on 5090FE from `~/.local/state/ofeb100/preserved/st1-local-attempt/`, both SHA-256 values verified.

- `ST-1.patch` — `8e363a229c25e5537780d18b24ffabfd38363fdc4949d8104123d9beff4402cd`
- `checkpoint.md` — `8cf958349956a55dc6132458f66fa8b4260b951c3945fee2e3f4d87cfa06a9e0`

Applied the patch in isolation. Kept its entry points and common harness delegation. Retained the original fixture keys instead of inferring identities from input attributes or reverse-matching payloads. Replaced four nonempty-stdout checks. Removed dead in-process loaders. The former prototype exposed the checkout, reloaded per case and serialized both values after the second call. The bridge now snapshots each return immediately in one module per submission. Only repeat-call language and protocol metadata changed in the assignment contracts. No reference, expected value or fixture changed.

Reuse sources include the P7 namespace and comparison pattern in `results/p7-2026-11-11/runner/p7_runner.03676747.archive.py`, q23's data-only response, q29/q33 import policies and the selected-row and truncation rules in `e47ff6c:tools/campaign/{final_scorecard_v2,verify_reconciliation}.py`. See [scorecard correction](https://github.com/Helminiak/LLM-Setup/issues/36#issuecomment-7662717694). Claude's local `claude-acceptance/s2-challenge-q23-q34.md` and `s2-batch2-q21-q31.md` supplied the counterexamples. [Independent q33](verification/st1/indep_q33.py) is the unchanged `work/s2-r1/indep_q33.py` (SHA-256 `e6766ca4f304b5c119549391ef689e2e9429dbc33917845052c61df7277ef103`).

## Reproduce without inference

Run in the trusted checkout on the Linux qualification host. Requires Bubblewrap with user, PID, mount and network namespaces, the Ubuntu x86-64 library layout and `/usr/bin/python3` with safe-path support. Verified on 5090FE, Ubuntu 26.04, Python 3.14.4. The restricted nested shell could not create namespaces and correctly produced an infrastructure-invalid result. There is no unsandboxed fallback. Mac authoring can prepare packets, with execution checked on Linux.

```sh
cd tools/campaign/ofeb100
python3 -B -m unittest -v test_st1
python3 -B verify_st1.py > /tmp/st1-replay.jsonl &&
    cmp /tmp/st1-replay.jsonl verification/st1/matrix.jsonl
python3 -B validate_assignment.py q22 --json
```

The sweep runs the actual validator in JSON mode, without rewriting task receipts. [Recorded matrix](verification/st1/matrix.jsonl), SHA-256 `4b8509120f6c75dd264bb54ea23a973523d1d1f6c321a894bd6b1cd16e7b3684`, reproduced byte-for-byte. Historical per-task receipts predate this change and cannot establish acceptance.

- 18 tests passed. They include filesystem invisibility independent of the open hook, grader-module and stack lookups, q22 in-place mutation, reused return objects, first/second/third-call defects, a stateful sequence, independent q33, timeout, broken graders and mocked runner-to-scorecard execution.
- 20 references and 20 shipped alternatives passed 394 whole-return comparisons each set. All 80 load/call × SystemExit/os._exit probes failed with zero credited comparisons. The exact 18 bypass targets account for 314 comparisons per set and 72 exit probes.
- 54 of 61 shipped mutants completed and mismatched. The q38 m3 probe now retains its wrong population substitution even on missing-target input without raising StopIteration. Seven q27/q28 probes import the hidden reference, so they receive zero credit. The sweep tolerates those recorded exceptions as evidence of exclusion. The normal validator **fails** q27 and q28. The other 18 pass the mechanical checks only.
- The synthetic scorecard test charges both rows, 60 completion tokens and 4 seconds for one acceptance, giving 900 accepted/hour. A truncated grader pass fails the risk gate. Missing reasoning counts stay null. These are fixture values. No model requests or GPU runs were made.

## Integration contract

Keep the existing task directory, validator and check command. Include `protocol.py`, `ofeb_harness.py` and `ofeb_child.py` alongside the validator in isolated authoring packets. Mark `check.protocol` as `ofeb-grade/1` only after converting. The check remains `python3 tools/campaign/ofeb100/tasks/qNN/grader.py .`, reading `model_output.txt`. The consumer verifies this declaration and runs the resolved trusted file without a shell or a Git-directory search. Unmigrated checks fail closed.

Use [q22](tasks/q22/grader.py) for an independent `expected(payload)` function, [q35](tasks/q35/grader.py) for a fixture-stem dictionary, or [q29](tasks/q29/grader.py) for literal case results. A minimal grader for the latter format is

```python
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases

if __name__ == "__main__":
    run_cases(__file__, None, "reconcile", scenarios="input",
              imports="collections dataclasses fractions functools itertools math operator typing".split())
```

- Use unique case names in `cases.json` under `cases`. Each row selects one JSON input via `fixture` relative to the task, or via the indicated field (`input`, `name` or `fixture`) in `fixtures/scenarios.json`. No silent fallback on missing fixtures. Literal keys belong in `row.expected`. Never put hidden fields in public payloads. q39's input action is part of the rule table being audited.
- One fenced Python module defines the named one-argument API. Supply `imports` only where the prompt names a list. Normal standard library loading and future annotations are supported. The contract uses native JSON dictionaries with string keys, lists, integers, booleans, strings and null. Exact types, complete keys and ordered lists matter. Use explicit integer pairs for rationals. New multi-argument or partial-output tasks need a reviewed adapter before admission.
- Default `execution` is `repeat`. The worker keeps module state across all cases, calling twice per case with fresh equivalent values. For a true sequence set top-level `execution` to `sequence` and list each step once with its own expected result. Put restart or reset events in the sequence explicitly. Parent-built expectations and serialized inputs stay independent of the submission.
- The parent launches a fresh Bubblewrap namespace for each submission. Only runtime libraries, Python and the worker are mounted read-only. No checkout, home, host process tree, network interface to the host, secrets or holdout files are mounted. The environment is cleared and hash seed fixed. Limits are 12 seconds wall, 6 CPU seconds, 256 MiB address space, 4 MiB output, 32 file descriptors and no child processes. The Python import and I/O rules are task checks. The OS boundary protects the grader. This is a controlled local-model design without an exhaustive adversarial security claim.
- The worker reports readiness, one JSON return per planned call and a completion marker. The parent requires successful termination and the complete typed response before comparing. Only the parent emits `ofeb-grade/1` with task, planned count, assertions, failed case/call pairs, verdict and failure. Exit 0 accompanies pass, 1 reject and 2 invalid. The consumer checks both the envelope and the status. Only completed `mismatch` comparisons count as mutation failures. Timeouts after readiness, exits, execution errors, malformed artifacts and invalid result shapes receive no mutation credit. Startup, oracle, command, outer-timeout and envelope failures invalidate the measurement. One assertion is one complete returned dictionary comparison. Invariant independence still requires human review.

## Frozen selection and measurements

The trusted, reviewed `MANIFEST.json` must eventually contain an ordered `qualification` list of distinct short IDs. Each selected entry under `tasks` must carry `state: ACCEPTED`, `split: qualification`, the `independent_review` evidence identifier, and the two hashes returned by `qualification.revisions(directory)`. Extend the manifest state vocabulary at freeze. Reviewers must verify the receipt before setting these fields. Code checks presence and revision identity and cannot establish reviewer independence. Generate proposed hashes from `tools/campaign` without changing the manifest, for example

```sh
python3 -B -c 'from ofeb100 import qualification as q; print(q.revisions(q.ROOT / "tasks/q22"))'
```

`version` covers task, spec, reference, alternative, fixtures, cases and mutants. `grader_revision` includes the adapter, harness, child, protocol, validator, runner and qualification logic. Pin the checkout and manifest bytes for replay. The normal suite JSONL must match the selected task objects in order, including prompts, seeds and budgets. Only qualification entries may be opened. Keep the 20 sealed holdouts on the separate finalist path.

Use the existing guarded runner once per distinct configuration. OFEB disables repeats and escalation. It reserves one exclusive directory under `RUNS/ofeb100/<manifest SHA>/<configuration SHA>`. Both lanes must share this evidence root. Changing arm label, GPU or port does not create another attempt. Keep partial directories and invalid rows for Hermes to reconcile. Never replace individual rows.

`ofeb-measurement/1` records task id, versions, manifest SHA-256, domain, risk flag, budget, review id, spec model hash, configuration digest, arm and GPU, grade envelope, counted acceptance, failure, truncation, actual completion/reasoning tokens, request and grade milliseconds, artifact SHA-256, workdir and error. Missing measurements are null. No reasoning estimate is substituted. A length finish always costs an attempt even if the grader passed. Missing finish status, infrastructure or grader errors preclude a score.

Use `compare.py --pattern 'ofeb-*.json'` against the exact frozen run files. The comparison rebuilds all metrics from the ordered per-task records. Duplicate configurations, missing tasks, repeats, incompatible revisions, inconsistent grades or invalid runs prevent ranking. Ratios use all selected request milliseconds and completion tokens including failures and truncations. Grading time is separate. Missing summands propagate to the total and dependent ratios. Domain results and the all-required risk gate remain visible. A missing risk subset has no gate result.

## Handoff and exclusions

**Exclude all 40 checked-in tasks and all unreviewed later work from scoring.** No task or model is promoted by this PR. Preserve [baseline](BASELINE.md), [evidence register](EVIDENCE-REGISTER.md) and [acceptance standard](ACCEPTANCE-STANDARD.md). ES outright remains $50 per point, 1,250 cents per tick. Keep exact quantities, integer cents, rational averages, explicit rounding, receive-time causality and single charging of costs. E01/E02/E05–09 inform Flow42, Bookmap and TTW behavior, E03/E04 define the research conventions, and E10 informs reconnect cases. None supplies automatic commercial ground truth.

1. **Hermes** keeps ST-1 and dependants gated through Claude review. Reconcile q34 separately. Route q27 and q28 for bounded correction. Both references lose the old denominator when adding to a fractional average (the fills 100, 101, 102 produce 168 instead of 101). q27 also requires three working contracts after cancellation instead of zero. Resolve cent rounding, add independent boundary cases and replace the seven reference-import probes with self-contained targeted mutants. Never mount the reference to make a probe run.
2. **Claude** challenges this exact SHA independently. Preserve prior rejections. q21/q22 need nonpositive-estimate and event-floor witnesses, q25/q26 freeze, multiple-testing and LOSO controls, q29/q30 full-fill removal and missing-stop risk, q31 untested quantities, q23/q24 variable ranges and session authority, q33/q34 multi-leg and variable drawdown controls. Check the remaining tasks for undocumented vocabulary, state and quantitative coverage. The mechanical sweep cannot resolve those findings.
3. **5090FE Codex** reconciles newer packets against these adapters after acceptance, then migrates remaining approved assignments. q13/q15 remain blocked in the base manifest. q14/q16/q19/q20 await independent challenge. Reconcile q01 priority retention and foreign-session increments with the latest review. Carry forward Stage 1 specification repairs and exact numerical oracles. Keep unsupported contracts out of the freeze. Hermes owns subsequent guarded dual-GPU qualification and the independent scorecard review.
