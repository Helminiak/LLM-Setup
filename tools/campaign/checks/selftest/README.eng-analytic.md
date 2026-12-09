ENG07 / ENG08 standalone qualification
====================================

Run from any directory (no model, GPU, service, network or non-stdlib package):

    python3 -B tools/campaign/checks/selftest/run_eng_analytic.py

The retained `eng_analytic_transcript.txt` is the actual final run, not an
illustration. Timings are measured wall times and will vary on rerun. Each
grader emits exactly one score line and exits zero only at full marks.

Artifacts
---------

- `eng07_reference.py`: integer-only ratios and half-even decimal formatting.
- `eng07_wrong.py`: float arithmetic, sample variance, interpolated percentiles.
- `eng07_wrong_rounding.py`: correct exact arithmetic but half-up rounding.
- `eng08_reference.py`: a lock around each complete transition and snapshot.
- `eng08_wrong.py`: the prompt's arrival-ordered, check-before-lock starter.
- `eng08_wrong_atomicity.py`: ordering fixed, but deduplication outside the lock.
- `run_eng_analytic.py`: schema validation and 25 positive/negative grader runs.
- `eng_analytic_transcript.txt`: complete stdout with scores, exit codes, timings.
- `eng_analytic_verification.json`: before/after hashes and final artifact hashes.
- `eng_analytic_checkpoint.md`: compact completion checkpoint.

All solution modules are retained on purpose. Graders do not import these files
or otherwise depend on the selftest directory. Temporary model_output.txt files
are created by the selftest runner and removed after each invocation. The grader
materialises `eng07_candidate.py` or `eng08_candidate.py` in its argv[1] workdir.

Contracts and coverage
----------------------

ENG07 has 50 scored cases with multiple assertions per case: empty inputs,
one-shot iterators, nonmutation, strict types and errors, positive/negative ties,
zero normalization, population variance, large integers and cancellation, and
nearest-rank boundaries. Its oracle uses Fraction plus Decimal at precision 800;
the reference formats integer quotients directly. The oracle's precision margin
is chosen for the bounded fixtures, not imposed on candidate inputs. The prompt
requires exact results for arbitrary integer magnitudes.

ENG08 has 35 scored cases with multiple assertions per case: out-of-order and
equal-sequence arrivals, global IDs, changed-payload retries, stale acceptance,
negative/zero contributions, snapshot detachment, independent instances, and
barrier-coordinated parallel calls. One case parks the first add at each of its
Python line boundaries, then runs a duplicate until completion or contention on
a native lock held by the first call. C-call profiling observes those locks; it
does not substitute candidate locks. This rejects check-before-lock code without
relying on a lucky thread schedule. Lock, RLock and nested RLock references pass.

Assumptions and boundaries
-------------------------

- CPython 3.10+ and native standard-library threading.Lock/RLock profiling for
  the deterministic duplicate interleaving test. The recorded interpreter and
  version are in the verification JSON. Tests are not proof of every possible
  concurrency schedule; they exercise explicit interleavings and invariants.
- Inputs and return semantics are fully specified in the two prompts. ENG08
  needs no invalid-input validation. Conflicting duplicate payloads are tested
  sequentially; concurrent duplicate workloads have identical payloads so every
  legal linearization has the same final expected state.
- Candidate execution is limited to 15 seconds per grader. Suite check timeouts
  are 30 seconds. The outer selftest subprocess limit is 25 seconds. The hang
  control verifies the actual grader timeout. These are local correctness tests,
  not a hostile-code security sandbox.
- The graders accept a single fenced python module or an unfenced module;
  prompts still require exactly one fenced python block. Extra prose and
  multiple blocks fail. Candidate stdout cannot certify a pass. Crashes,
  early exits and missing result receipts fail.
- Standalone qualification is VERIFIED. Campaign-runner integration is UNTESTED.
  The existing runner requires SHA256SUMS pins. This task deliberately did not
  edit that manifest, existing suites/graders, services, configs, or the index,
  and made no commit. Another writer added new-grader entries to SHA256SUMS
  during this task; that external change was preserved. Verification records
  the baseline discrepancy rather than claiming the shared tree was unchanged.
- The requested ~/.local/state/codex/checkpoint.md location is outside the
  writable roots for this session. The checkpoint is retained beside this file.
- No issue/PR was identified for this isolated authoring task. GitHub checkpoint:
  NOT PUBLISHED. Local technical qualification and publication are separate.
