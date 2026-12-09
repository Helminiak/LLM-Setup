# Independent offline review — model-evaluation campaign framework\
\
**Disposition: do not spend further GPU time on campaign measurements yet.** The supplied framework can silently attribute another configuration’s answers to an arm, certify unproven grading, rank incompatible runs, and erase retry failures. Fusion algebra is checked against an assumed layout, not against runtime row semantics.\
\
This is an independent source review, not operational approval or supervisor dispatch. All 19 files in "'`inputs/` were read. No lane, service, GPU, remote machine, source file, or campaign state was changed. The only requested output is this review. No subagents were used. The trusted operational policy bundle, launcher prompt, work package, and installed host state were not supplied; installed enforcement and operational readiness are therefore unverified. This review does not admit mutable fleet work.'"\
\
Line references below refer to the supplied files. Severity: **Critical** can invalidate attribution/acceptance or bypass authority; **High** can materially bias rankings, destroy another run, or lose results; **Medium** weakens interpretation or diagnostics. Findings are ordered primarily by silent measurement-corruption risk. The five already-discovered defects are not repeated; remaining gaps in their fixes are identified separately.\
\
## 1. Critical — the answering model is assumed, and the inspected endpoint may not even be the queried endpoint\
\
**Evidence:** "'`runner.py:243–258, 423–451, 457–459`, `preflight`, `main`, `run_task`.'"\
\
**Failure scenario:** an arm claiming a particular model, adapter and GPU can record answers from an unrelated local server, even after printing properties from a different server.\
\
"'`/props` is fetched from the supplied endpoint, but only alias/context are printed, neither is checked, and neither is saved. Generation reconstructs `http://127.0.0.1:PORT`; it discards the endpoint host, scheme and path. In server mode with `--endpoint`, generation uses the **spec port**, not the endpoint port. Request mode takes only the final colon-delimited component as a port; URLs with paths, TLS, IPv6 or explicit remote hosts are mishandled. Local artifact preflight says nothing about a preloaded answering process. The payload defaults to model `local`, not the spec alias. Health 200 is not identity. A stale or racing listener can satisfy it.'"\
\
**Impact:** silent corruption of the entire arm, not merely wasted runtime.\
\
**Fix:** use one parsed, validated base URL for properties and generation. For local lanes, bind an exclusive lease to boot ID, PID/start time, systemd InvocationID/cgroup and listener socket ownership. Verify executable/build hash, effective argv/environment, GPU UUID, all model artifacts and adapter state against a normalized effective configuration. Save this attestation and its digest in the record; check the same process generation before/after requests and invalidate on changes. For remote endpoints require an authenticated server-side attestation tied to that server generation and loaded immutable artifacts. Alias and response "'`model` strings alone do not prove identity. Reject server-mode endpoint overrides unless explicitly implemented as verified reuse.'"\
\
## 2. Critical — artifact checks do not cover the configuration being claimed\
\
**Evidence:** "'`runner.py:55–88, 101–150`; both experiment specs’ `artifacts` and `adapter` fields.'"\
\
**Failure scenario:** replacing the adapter, executable or second model shard changes the model producing answers without changing the recorded configuration identity.\
\
Only the first model shard, PLE and mmproj are required. The specs supply only 16-hex prefixes. No binary or second-shard digest is required. The nested adapter path has **no digest**, and target-name resolution is not adapter identity. The generic artifacts loop cannot directly hash nested "'`adapter.path` through the existing key mapping. `skip_target_check` also bypasses compatibility.'"\
\
There is a remaining **false-acceptance** cache problem distinct from the already-found false refusal: a cached digest matching the declaration returns without rereading bytes. Same inode/size/integer-second mtime does not prove unchanged contents. "'`use_cache=False` still reads and writes a predictable `.sha256.nocache` sidecar; it does not force a hash if that sidecar exists. `postrun_acceptance.py:143–147` also trusts returned cached hashes directly. Artifact replacement between preflight and loading is unchecked.'"\
\
**Impact:** silent treatment misattribution, including an adapter at the wrong strength or with different weights.\
\
**Fix:** define a complete artifact manifest with full SHA-256 values for every shard, auxiliary file, adapter and executable/build. Hash adapter.path explicitly. Force-read must genuinely skip cache lookup and avoid sidecar writes. For measurements use verified immutable snapshots/content-addressed files; hold that identity through loading and attest the loaded generation. Save actual full digests, not just declared prefixes. Cache metadata can optimize discovery, not provide measurement authority.\
\
## 3. Critical — candidate execution can manufacture an acceptance exit code\
\
**Evidence:** "'`numeric_check.py:26–35, 48–59`; `eng05_grade.py:43–54`; `eng06_grade.py:32–44`; `runner.py:311–315`.'"\
\
**Failure scenario:** a candidate executes "'`os._exit(0)` at import, or prints a passing score before crashing, and the runner records acceptance without the required tests succeeding.'"\
\
The numeric checker imports arbitrary candidate code in its own process. A fenced candidate containing a definition plus an import-time "'`os._exit(0)` exits the checker successfully before its cases run. Catching `Exception` does not address process exit. The ENG wrappers ignore the hidden test process’s return code and parse the first score-looking text from combined stdout/stderr. Candidate output can supply `28/28` or `11/11 assertions passed`; a later failed test process does not prevent acceptance. Deterministic mocked probes confirmed **both wrappers return 0 when the hidden subprocess returns 1 with matching score text**.'"\
\
All candidate execution also inherits the reviewing user’s filesystem permissions and environment. Working-directory isolation does not prevent modifying checkers, other runs, authorization files or artifacts.\
\
**Impact:** silent false acceptance and possible cross-run/evidence tampering. This does not require assuming malicious model intent: import-time exits and diagnostic score text can be accidental.\
\
**Fix:** execute candidates in a restricted separate process with no credentials, no network, read-only grader/tests, private scratch space and bounded resources. Keep the grader coordinator outside that sandbox. Require successful child completion **and** structured assertion results emitted by trusted test code on a separate protected channel. Treat missing results, process exit during import, crash or timeout as errors. Never derive test authority from candidate-visible stdout. A zero "'`check_rc` is authoritative only after that boundary is established.'"\
\
## 4. Critical — acceptance schema and authority checks fail open\
\
**Evidence:** "'`handover_guard.py:143–191, 245–263, 337–349`; `runner.py:91–99, 383–384, 403`.'"\
\
**Failure scenario:** a release marker hashes an acceptance file containing "'`[]`, and the guard authorizes it without checking verdict, requests, interval or baseline.'"\
\
After parsing acceptance JSON, the guard checks those fields only **if** the parsed value is a dict; there is no rejection otherwise. A mocked offline call to "'`validate_release` with `[]` returned **0** while all ordinary file/socket/unit predicates were satisfied. Acceptance generation timestamps have an upper-age check but no future-date check. Legacy handover validation accepts a claimed lane generation when live `unit_state` is empty: `elif got and claim != got` silently skips the comparison on inspection failure. Released entries can name arbitrary units rather than the canonical qualification units, and campaign classification accepts any cgroup containing `/exp-`, not a registered campaign lease.'"\
\
Separately, the production runner’s "'`--allow-locked` bypasses **both** lock refusal and nonzero guard verdict. “Tests only” is help text, not enforcement. Same-user ownership plus a digest of caller-selected directive bytes proves file integrity, not that the current owner approved that directive/task. No pinned directive authority is checked here.'"\
\
**Impact:** unauthorized work can generate apparently legitimate measurements and violate qualification/resource ownership.\
\
**Fix:** reject every non-object/malformed acceptance and validate a strict versioned schema, finite timestamps with both age bounds, exact canonical unit mapping and complete live generation evidence. Fail closed on inspection failure. Move the test bypass into an injected fake backend that cannot access real services/artifacts; production execution must have no bypass. Bind owner authorization to a trusted approved directive digest and scoped lease/task identity rather than caller-selected text. Treat campaign recognition as lease verification, not a unit-name substring.\
\
## 5. High — comparison signatures do not describe the executed experiment\
\
**Evidence:** "'`compare.py:36–68`; `runner.py:285–298, 411, 487–492`.'"\
\
**Failure scenario:** two suites with the same filename/task IDs but different prompts, token limits or graders are ranked together.\
\
"'`signature` reads per-row `max_tokens`, which the runner never writes: budgets are normally all `None`. It hashes IDs rather than task contents, uses only the suite basename, and records `spec.suite` even when `--suite` selected another file. It does not validate task/repeat multiplicity or the planned Cartesian product. Python’s built-in `hash` is process-randomized and unsuitable as a durable experiment identity, although equal tuples do match inside one invocation. The largest signature group is ranked, even if it excludes the requested baseline.'"\
\
**Impact:** silent comparison of different workloads or graders; partial/corrupt records can appear eligible.\
\
**Fix:** save the resolved suite content digest, ordered task definitions, prompts, executable checks/dependencies and hashes, actual budgets, seeds, planned repeats and completed attempt matrix. Build a canonical cryptographic protocol signature and validate it from rows. Keep treatment artifacts out of the common-workload signature, but require verified attribution and declare allowed treatment differences. Select the baseline’s cohort explicitly; report all other cohorts separately. Validate summaries from raw rows instead of trusting arbitrary loaded summaries.\
\
## 6. High — escalation merges incompatible evidence and conceals errors\
\
**Evidence:** "'`runner.py:462–476, 487–492`.'"\
\
**Failure scenario:** a rejected first answer and passing retry produce "'`accepted: true` beside the first answer’s nonzero `check_rc`, hash and workdir; a failed HTTP retry becomes a normal decided rejection with zero summary errors.'"\
\
The row keeps the first response’s "'`ok`, `truncated`, `finish_reason`, text hash, chars, workdir and most timing/evidence fields. Retry metadata retains only four fields; retry error, finish status, estimate and grading location are discarded. A truncated retry is treated as decided because truncation remains false from the first attempt. Error retries leave `ok: true`, so the runner may exit 0. If one attempt has exact reasoning counts and the other only estimates, summing exact counts into a non-null field makes `summarise` ignore the other attempt’s estimate.'"\
\
The escalation setting is absent from both saved spec and arm identity. Single-pass and retry policies can share an arm name, files and comparison signature. "'`first_pass_rate` and `first_pass_of_decided` become eventual-success rates after retry.'"\
\
**Impact:** silent evidence contradictions, hidden errors, wrong token costs and mislabeled first-pass performance.\
\
**Fix:** retain an immutable full attempt list per task, each with request settings, response, status, token provenance and grade. Derive task-level final success separately. Count actual attempts, errors and truncations; preserve first-pass success independently of eventual success. Include retry policy, trigger, effort and budget in effective configuration/identity. Sum per-attempt measured/estimated costs with explicit provenance.\
\
**Comparability:** retry-inclusive accepted/hour is a valid **policy throughput** comparison against single-pass only when the intended estimand is end-to-end task completion under an explicitly declared policy, with the same workload and full costs. It is not a single-pass model/effort quality comparison. These belong in distinct protocol cohorts or an explicitly labeled policy experiment.\
\
## 7. High — errors disappear from success-rate denominators and token costs\
\
**Evidence:** "'`runner.py:257–270, 326–358`.'"\
\
**Failure scenario:** one accepted request plus many failed requests reports a perfect first-pass rate and a cheap token cost per acceptance.\
\
"'`done` excludes `ok: false` rows; both first-pass denominators and token sums use only `done`. An offline probe with one success and one 900-second error reported `first_pass_rate: 1.0`, `errors: 1`, and only the success’s 100 tokens. Main’s supplied elapsed time does charge the failed request’s time, so it does **not** turn that timeout into free wall time. A direct `summarise(rows, arm)` call without elapsed excludes error wall time as well. `decided` also includes unchecked successful rows with `accepted: None`, treating ungraded answers like decided failures.'"\
\
**Impact:** silent optimism in reported quality and token efficiency; wall throughput in main is better protected but not sufficient.\
\
**Fix:** report scheduled-task success rate, completed-graded success rate, decided graded success, availability/error rate, and missing-work counts separately with explicit denominators. Sum all known attempt costs, including errors; unknown timeout tokens must remain **unknown**, not zero. Reconcile server usage by request ID where available. Exclude unchecked rows from correctness denominators. Always include error wall time in fallback elapsed accounting.\
\
## 8. High — truncation is filtered in one metric but can still receive acceptance credit\
\
**Evidence:** "'`runner.py:299–315, 327–358`.'"\
\
**Failure scenario:** a length-limited answer happens to satisfy a permissive checker and increases accepted/hour despite being an incomplete deliverable.\
\
The runner grades all truncated outputs and defines "'`acc` without excluding them. A probe with one `accepted: true, truncated: true` row reported zero decided attempts but one accepted and 100% first-pass rate.'"\
\
**Impact:** silent success inflation if the campaign requires a complete response.\
\
**Fix:** freeze an explicit policy: for completed-answer engineering measurements require a recognized completed finish reason and successful grade. Preserve "'`raw_check_pass` separately; truncation remains an unsuccessful/censored attempt. If partial output is intentionally acceptable, define that estimand explicitly and label it separately. Unknown/missing finish reasons are not proven completion.'"\
\
**Adequate now:** ordinary successful truncated rows are correctly excluded from "'`first_pass_of_decided`, while their reported completion/reasoning tokens remain in totals. Keep that principle. Do not remove truncation costs from tokens-per-success; costs of all failed attempts belong there too.'"\
\
## 9. High — the grading-directory repair lacks a unique run identity\
\
**Evidence:** "'`runner.py:456, 495–496`; `selftest_concurrency.py:126–165`.'"\
\
**Failure scenario:** two invocations of the same arm overwrite each other’s candidate files, or rerunning an arm destroys the evidence referenced by an older record.\
\
Paths include arm/task/repeat but no run UUID. Sequential reruns overwrite historical workdirs; same-arm concurrent invocations collide. Second-resolution result filenames can overwrite too. The concurrency selftest uses **different arm IDs**, so it cannot detect this remaining scope of collision.\
\
**Impact:** silent wrong-answer grading and unreproducible prior evidence.\
\
**Fix:** allocate an exclusive unpredictable run directory once per invocation, then per-attempt directories beneath it. Use exclusive creation/atomic record writes with run UUIDs. Save response/candidate/check evidence and digests in that immutable run bundle; verify hashes when regrading. Validate IDs as path components. Add same-spec concurrent and sequential-rerun offline regressions.\
\
## 10. High — fused row order remains unproven by both “equivalence” tests\
\
**Evidence:** "'`fuse_qkv_gate.py:104–113, 117–134`; `verify_fused.py:101–123`; fused spec’s `pre_registered_expectation`.'"\
\
**Failure scenario:** the runtime expects interleaved or permuted Q/K/V/gate rows but the converter emits contiguous qkv-then-gate blocks, and both verification scripts pass.\
\
Both references construct "'`concatenate([qkv_delta, gate_delta])`, exactly the layout assumption used in conversion. Random input does not make that assumption independent. Target names and output dimensions do not prove row semantics. The factor/residual tests are useful for algebra/strength **conditional on that layout**, but not its runtime correctness.'"\
\
**Impact:** silent adapter corruption that can masquerade as model-quality degradation or improvement.\
\
**Minimum non-circular test:** inspect the pinned runtime graph’s actual fused projection reshape/slice/permutation and the source checkpoint-to-runtime conversion mapping. Derive an independently specified row map from those consumers. On CPU, use uniquely tagged synthetic Q/K/V/gate deltas (covering head/group boundaries and each distinct attention layout), pass through the actual runtime projection plus slicing/reshaping, and compare named semantic outputs against a separate unfused reference. Basis vectors or an exact row-map assertion must cover all relevant indices; a few random aggregate vectors alone are weaker. Bind runtime/converter revisions and mapping evidence to the artifact. This needs no full-model GPU run.\
\
**Adequate now:** unchanged global alpha plus doubled B for doubled rank preserves alpha/rank scaling mathematically, conditional on runtime scaling semantics, finite representable tensors, and correct row mapping. Unchanged passthrough bytes and ranks are useful checks. Preserve those checks, but narrow the claim from “correct runtime fusion” to conditional algebra until the consumer test passes. Agreement on six downstream tasks is not a row-order proof.\
\
## 11. High — fused-file completeness is partly defined by the file being verified\
\
**Evidence:** "'`verify_fused.py:78–100, 113–135`; `fuse_qkv_gate.py:186–199, 201–220`.'"\
\
**Failure scenario:** an omitted or extra fused block is treated as expected because the expected fused-name set is read from the fused file itself.\
\
"'`fused_names` comes from `tf`; `expected = (set(ts) - consumed) | fused_names` cannot independently establish the required fused blocks. `blocks >= 30` is a magic lower bound, not exact source-derived equality. Extra fused-named tensors lacking a source pair are skipped by equivalence and can evade passthrough checks. Only the first compared block gets explicit rank/off-diagonal assertions. Base target existence is checked, but not comprehensive per-target base dimensional compatibility.'"\
\
Additionally "'`--validate-only --out PATH` never reads PATH: it validates newly computed in-memory tensors and returns. The writer does not reread the serialized output. NaN/Inf are not rejected throughout; `max(worst, NaN)` can leave worst unchanged, and first-factor/spread checks are insufficient substitutes for per-block finiteness and factor checks. Overflow detection is after scaling, applies another factor, and includes A, so it is not the stated pre-scaling B bound.'"\
\
**Impact:** false verification of an incomplete, malformed or non-finite artifact; unnecessary refusals from the conservative overflow bound.\
\
**Fix:** derive the exact required fused A/B names and shapes from source pairs and runtime/base metadata, independent of tf. Require exact block/tensor sets and check every block’s shape, finite values, scale and residual. Validate representability before multiplication. Reread the actual output file after serialization and make validate-only inspect that file. Replace contradictory docstring/output metadata saying alpha doubles with the actual unchanged-alpha/B-scaled scheme.\
\
## 12. High — GPU and port admission is observational, not an exclusive lease\
\
**Evidence:** "'`runner.py:126–142, 188–201, 217–240`.'"\
\
**Failure scenario:** two runners pass the same idle-GPU check and launch together, or teardown kills an unrelated process that acquired the old port.\
\
No atomic GPU/port lease spans preflight through teardown. Failed "'`ss`/`nvidia-smi` queries look like empty output; an unresolved GPU UUID also yields no busy entries. `allow_shared_gpu` bypasses the check through the spec. Deterministic unit names are stopped unconditionally at startup; a prior live invocation with the same ID/port can be stopped. Teardown identifies a fallback victim solely by **port**, then sends TERM and potentially KILL without verifying run ownership or PID start time. A port is not process identity.'"\
\
**Impact:** silent timing contamination, interrupted other work, or wasted runs; safety consequences exceed the measurement failure.\
\
**Fix:** use the supervisor’s authoritative atomic lease mechanism keyed by physical GPU UUID plus port, with owner/run generation fencing. Check command status and schema and refuse unknown GPU state. Use unique unit names; never clear an unowned unit. Stop only the unit/cgroup and PID generation captured for this run. If a different listener remains, report conflict rather than kill it. Verify unit/cgroup/process/VRAM release, not only a listener. Request-mode work also needs an authorized shared-server scheduling lease and explicit concurrency policy.\
\
## 13. High — teardown and persistence are outside essential failure paths\
\
**Evidence:** "'`runner.py:424–448, 453–496`, `run_task:272–275, 307–315`.'"\
\
**Failure scenario:** health or properties fail after launch, leaving a unit running; alternatively a checker timeout loses all previously completed rows despite the new request-error handling.\
\
The cleanup "'`try/finally` starts after startup, health and props. Health/props exceptions after `start_lane` leak the unit. Result writing occurs after the finally, so malformed response JSON/schema, checker timeout, filesystem/check-launch error, interrupt or teardown exception can escape without a record. The checker subprocess has a timeout, but no catch converts it into a row. Shell-created descendants are not necessarily terminated as a whole on timeout. Missing response choices become empty content with `ok: true` rather than a protocol error.'"\
\
**Impact:** mainly wasted/lost runs and leaked resources; silently biased surviving results if only completions are compared.\
\
**Fix:** establish lifecycle cleanup immediately after obtaining ownership. Journal run-start and each attempt atomically, then finalize a partial/error record from an outer finally. Validate response schema. Distinguish request, protocol, grading and infrastructure errors. Terminate checker process groups/sandboxes on timeout and preserve diagnostic evidence. Record teardown success/failure separately and retain partial results on interruption.\
\
**Adequate now:** HTTP errors and common timeout/connection errors are retained as "'`ok: false` rows and main continues. Preserve this improvement; extending a timeout alone is not robust accounting. Client timeout must also be reconciled with server-side completion/cancellation before the next request, or abandoned work can consume the next task’s lane time.'"\
\
## 14. High — post-run acceptance does not prove this qualification interval and both lane histories\
\
**Evidence:** "'`postrun_acceptance.py:50–85, 97–136, 153–205`.'"\
\
**Failure scenario:** requests pooled from old runs or only one lane satisfy aggregate span/gap tests while the other qualification lane was absent or unstable.\
\
Journal records are not bound to a run/lease generation or filtered to the declared window. Coverage/gaps pool all lanes and workloads. Current endpoint inspection cannot prove historical identity/stability, and control-lane verification unconditionally returns rc 0 even when serving is false or PID identity is unavailable. Failures are reported, but no explicit qualification thresholds or per-lane coverage predicates are enforced here. Accepting rc 2 from the external baseline verifier relies on an unavailable exit-code contract.\
\
Date parsing assumes an abbreviated end time, same date and local timezone, appends seconds blindly, and cannot safely represent timezone/midnight boundaries. If end parsing fails, "'`end_ts=None` is still compared with now, raising TypeError. Journal parsing ignores bad JSON initially but the gap pass reparses without handling it, causing a later crash.'"\
\
**Impact:** false release eligibility and unsupported qualification claims; parser defects can also only block/waste acceptance.\
\
**Fix:** use an immutable declared run manifest with aware start/end instants, required lanes/workloads, generations and explicit acceptance predicates. Filter and validate the journal once, bind it to that run, and calculate per-lane coverage/gaps/identity continuity. Reject missing control identity/service when required. Define and pin the baseline verifier’s result schema. Preserve measured failures without silently redefining qualification as passing; whether failures are allowed must come from the approved criteria.\
\
## 15. High — release mutates resources before validating current authority and evidence\
\
**Evidence:** "'`release_record.py:42–66, 83–108, 121–150, 172–206`.'"\
\
**Failure scenario:** a stale accepted record is selected despite a newer failed interval, qualification units are stopped, and only the later guard check discovers that release was unauthorized.\
\
Selection finds the latest **accepted** file, not necessarily the current run or latest verdict. Before stopping, it does not securely snapshot/hash-and-parse the same evidence bytes, enforce freshness/current baseline/current lock identity, or run equivalent full authorization validation. Hashing the file again when building the marker can attest different bytes than those inspected. The directive need only exist. "'`pid_on` conflates failed inspection/no visible PID with absence. A fixed `.tmp` record path and no transition lock also allow concurrent release interference.'"\
\
**Impact:** protected resources may be interrupted prematurely; a subsequent refusal cannot undo the stop. Release evidence can overclaim absence.\
\
**Fix:** complete all read-only authority, schema, freshness, run, baseline and generation checks before any stop. Consume exactly one securely read acceptance snapshot tied to the current qualification. Hold the authoritative transition fence; stop only the authorized captured generations. Treat socket visibility/command failure as unknown. Publish evidence atomically with a unique temp path after proving release. Validate prerequisites before mutation, then verify results afterward.\
\
## 16. Medium — throughput mixes lifecycle boundaries and uncontrolled host conditions\
\
**Evidence:** "'`runner.py:426–452, 483–490`; baseline spec GPU 0 versus fused spec GPU 1; `autodispatch.py:98–106`.'"\
\
**Failure scenario:** a server arm is charged teardown time but not load time, while request reuse has neither, and simultaneous host contention or different GPUs is interpreted as treatment speed.\
\
The measured interval begins after startup/properties and ends after "'`stop_lane`. It includes grading and retry time, appropriately for end-to-end completion, but mixes service lifecycle cost asymmetrically. Different repeat counts amortize fixed teardown differently. There is no implemented fixed-seed **interleaving** across arms despite the runner docstring: each invocation loops repeat/task in fixed order. Warm caches, task order, concurrent paging and different physical GPUs can confound rates.'"\
\
**Impact:** silent timing/ranking bias, without necessarily changing correctness.\
\
**Fix:** define separate steady-state serving, end-to-end task-policy, and lifecycle-inclusive metrics with explicit timestamps. Record host/GPU UUID/model, resource samples and competing workloads. Use balanced/pinned seed schedules, warmup policy and paired/counterbalanced hardware assignments appropriate to the question. Repeats need not inherently make a rate incomparable, but protocol, task weighting, cache/lifecycle boundaries and uncertainty must match; the present exact-repeat guard is conservative yet insufficient.\
\
Completion-token cost omits prompt tokens: name it "'`completion_tokens_per_accepted`, or include separately measured input/output/total token costs. Estimated reasoning chars/4 and exact tokenizer counts are different units of evidence; retain them as separate aggregates rather than mixing them under an unqualified `reasoning_tokens`.'"\
\
## 17. Medium — memory admission is absent and mmap is not a memory-limit exemption\
\
**Evidence:** "'`runner.py:91–150, 164, 195–196`; both specs’ `memory_max: 16G`.'"\
\
**Failure scenario:** two admitted arms page heavily or encounter cgroup limits, changing throughput or failing, although preflight claims memory headroom is checked.\
\
No host-memory, swap, pressure, power or reservation check is implemented. "'`MemorySwapMax` is copied from `memory_max` rather than specified independently. mmap reserves address space without requiring the whole 41 GB file resident, so file size greater than 16G alone does **not** prove failure. But resident file-backed pages/page-cache charging and anonymous allocations still matter under cgroup limits; reclaim/refault traffic can produce severe stalls, and swap does not simply expand the allowable resident file cache. The supplied files do not establish the target kernel’s accounting or required working set.'"\
\
**Impact:** principally wasted runs and resource risk; silent throughput confounding if runs survive with different paging.\
\
**Fix:** declare independent resident/swap budgets and host reservations; admit under an atomic resource lease. Verify the pinned platform’s cgroup settings and representative CPU-side mmap/reclaim behavior without loading the GPU model. Record memory.current/peak, memory.events, swap, major faults, PSI and per-device I/O during later authorized measurements. Size limits from observed working sets, not artifact size alone.\
\
## 18. Medium — supplied checks do not establish complete engineering correctness\
\
**Evidence:** "'`numeric_check.py:37–59`; `build_suite.py:44–49, 80–116`; `eng-core.jsonl:2, 5–6`.'"\
\
**Failure scenario:** a hard-coded function matching eight numeric examples passes despite violating the general contract, or a valid interpretation of float rounding fails due to an unstated decimal convention.\
\
Numeric acceptance never enforces float return type or the prohibition on using round(). Integers and even strings formatted as the expected outputs can pass. It has only one negative tie, no negative fractional ties/negative places, and no nontrivial ordinary cases outside the small fixed list. Decimal literals labeled “exact tie” are not generally exact binary floats; “round the supplied float” and “round its decimal spelling” can disagree. Comments for 1.23455/1.23445 further confuse the intended tie convention. A lookup table can satisfy the test.\
\
The fresh-ledger prompt does not explicitly give a complete callable/return interface, unlike the fix task’s supplied implementation. A hidden suite expecting the existing exact "'`window` signature/schema could reject a reasonable fresh implementation on an undocumented interface.'"\
\
The supplied directory contains **no** "'`serialize_check.py`, `check_text.py`, ENG05/ENG06 hidden tests or reference modules. Missing-import/signature coverage in those hidden tests cannot be asserted either way. The visible numeric checker actually imports the candidate in a fresh module, so it does not silently supply missing imports; keep that property. The retrieval command’s three independent multiline regexes cannot by themselves enforce exactly three lines/no extra text; whether the missing checker adds such enforcement is unknown.'"\
\
**Impact:** silent false acceptance or false rejection; full task-suite claims remain unsupported without dependencies.\
\
**Fix:** specify float semantics and interfaces precisely. Validate API/type/standalone imports, add independently generated ordinary/boundary/tie cases and independent reference or metamorphic checks. Execute actual repository integration acceptance where relevant. Supply and pin all grader dependencies and verify the dependency closure before launch. Retrieval should compare the complete normalized three-line result. Do not claim finite tests prove all implementations correct.\
\
## 19. Medium — distinct output counts and repeat totals do not establish independent evidence\
\
**Evidence:** "'`runner.py:251, 362–364, 454–459`; `selftest_concurrency.py:4–7`.'"\
\
**Failure scenario:** six task-specific deterministic answers repeated four times yield six “distinct outputs,” which is mistaken for sampler variation or independent evidence.\
\
"'`distinct_completions` pools hashes across different prompts; a probe with six invariant task answers across four repeats returned **6**. Distinct answers do not prove seed application, model identity or independence. Different seeds need not change a correct deterministic answer, and a server may ignore seed/sampling settings. Reasoning-only differences are not represented.'"\
\
**Impact:** silent overstatement of replication, stochastic variation and confidence.\
\
**Fix:** retain per-task/per-seed attempt identity and per-task uniqueness, full response hashes and effective request settings; verify parameter application through the pinned runtime. Report unique tasks, executions and seed replicates separately. Twenty-four executions of six tasks are **not 24 independent task samples**; repeated prompts cluster, ENG05 fix/fresh share a contract, and identical answers are further evidence of dependence. Use paired task-level analyses and appropriately clustered uncertainty; six heterogeneous tasks support only narrow benchmark claims. No supplied result records establish any claimed n=24 outcome.\
\
## 20. Medium — offline selftests and dispatch receipts overstate completion\
\
**Evidence:** "'`selftest_pipeline.py:44–54, 130–145, 165–177`; `selftest_concurrency.py:55–62, 138–149`; `autodispatch.py:48–58, 83–108`; `resource_sampler.py:61–65`.'"\
\
**Failure scenario:** a stale result file or invalid fixture lets a regression appear green, or dispatch records “done” despite failed/missing measurements.\
\
Pipeline expectations still assume five tasks (2 accepted + 3 rejected, rate 0.4), but the supplied suite has six; the analyser gets “no answer.” Its artifact-comparison assertion splits at “excluded” then asserts that the preceding substring does not contain “excluded,” which cannot establish inclusion. The concurrency test selects the latest matching record without binding it to this invocation. Its “good” serialization candidate returns a SHA-256 digest of JSON lines, contrary to the prompt’s JSON-string contract, and an aggregate accepted>=3 test can pass without detecting that mismatch.\
\
Autodispatch has no atomic receipt/dispatch lock, restart reconciliation or per-run IDs. “dispatching” after interruption has no recovery branch; unreadable state resets to waiting. “done” is written regardless of nonzero children and without validating artifact completeness. Thus a receipt is not verified successful campaign completion. The resource sampler returns only the first matching NVMe device and is not started/attached by the runner, so it cannot substantiate per-run paging claims as supplied.\
\
**Impact:** false confidence in offline readiness, duplicate/stuck work or lost measurements; resource evidence may omit relevant disk activity.\
\
**Fix:** derive test expectations from the pinned suite and assert exact per-task outcomes, errors, full attempt costs and comparison cohort membership. Use current-run IDs; add failure injection for attribution, same-arm overlap, grader exit spoofing, checker timeout, escalation errors/truncation, partial persistence and guard malformed schemas. Reconcile dispatch by durable child/run identities under the authoritative supervisor lease; distinguish dispatched/finished/failed/verified. Collect all relevant disks and associate samples with run windows.\
\
## What can be frozen\
\
- The single mutually exclusive LoRA flag emission in "'`argv_for` is adequate for the stated scale syntax defect; adapter identity and actual loaded configuration still require the fixes above.'"\
- Explicit HTTP/connection error rows and continuation are useful; preserve them while fixing remaining exception and accounting paths.\
- For ordinary successful rows, excluding truncations from decided-only quality while retaining their token costs is correct.\
- Duplicate task-ID rejection, non-assumption of correctness when no check exists, and fixed hidden-test denominators are useful safeguards. Denominators alone do not authenticate a test run.\
- Marker no-follow/regular-file/ownership/mode checks and parsing/hashing the same secure evidence bytes are useful integrity primitives. They do not establish owner approval or validate missing schemas.\
- LoRA global-alpha preservation, passthrough equality and factor-value **plus** residual checks are useful conditional checks. The factor test is not useless or wholly circular: it can catch lost strength. The unproven assumption is semantic row order.\
\
## Validation performed and limits\
\
All supplied Python files parsed successfully. In-memory probes exercised the supplied summary/signature functions and mocked only external file/process observations for grader/guard tests; they wrote no campaign data and launched no candidate, service or GPU process.\
\
Observed: error-excluded first-pass denominator; acceptance credit for a truncated row; pooled distinct count of six for 24 repeated deterministic answers; identical comparison signatures for different same-basename suite paths without content identity; both grader wrappers accepting a failed subprocess; release guard accepting a non-object acceptance document.\
\
The provided end-to-end selftests were **not** run: they reference absent target-host artifacts/checkers, write to campaign paths and open listeners. No performance, target-runtime, installed-policy or loaded-model claim was verified. There is no basis here to approve a new GPU run. The next eligible work is deterministic repair and CPU/mock regressions, followed by a separate independent review of the exact repaired revision.\
\
## Source identity\
\
Review session: independent reviewer in "'`/Users/rosalandgroves/codex-review/fw1`, 2026-12-07. No source revision was supplied; content SHA-256 pins below identify the reviewed snapshot. No operational approvals or leases were consumed. Outstanding prerequisites: complete grader/runtime/policy dependency closure, repaired attribution and authority boundaries, and independent exact-revision acceptance. No token-usage counter was exposed.'"\
\
"'```text'"\
autodispatch.py          359fe23160987f9834b0e3d3f63acf37f4807a4b1815f2a455746cc9875c05bb\
build_suite.py           7974eb406895e29d2c0f48889f90537c366b488618c0aab72751defa0774dac6\
compare.py               8b8834a6c63ffdb8ec18bc48fe72452d2255f329b894549defb89dceee433ab2\
eng-core.jsonl           a0bdff3db5951cd790ee1a3c461f6be6d61bad70635309aa364b3608de549ca9\
eng05_grade.py           701931cb27d65b8f43b8d25c7398720bcc4e592e74504b368170ed403df88339\
eng06_grade.py           ab16ba8db2007d0370e3797daf05b9a7fcc305fe53f2e481d876d1e30df4fb86\
exp-00-baseline.json      bc1d154138ce7450c696fa4e9a84317ecc9ed0cabf86e4934723006216c1e16a\
exp-01-pi-fused-s1.0.json 499134db228bf25b1de249e5ad7910cd5e971a260e59eca4c063fe7a5b6ff32b\
fuse_qkv_gate.py          277fcb74323f9c2fcc30e8dbbab2d2ebf4ec86866f4e856dcb8c4b97c87a735a\
handover-guard.sh         ffed2f73f86eae898aad05f982bd3dd355b5a82d7f094a82f5fd79becccb45c8\
handover_guard.py         659070dd202a72d1b05fc4700fe143305377a9abb39748450ba5025084010082\
numeric_check.py          b6aaa23813cacc24c5f18c4964d595685d29f1fc7497932db6395d4f23a58df4\
postrun_acceptance.py     10f714ab83236073ad090645094f6078056d5d71a3fd6d19d626ff556a12ba32\
release_record.py         ef05370c701e7c1924a2c901c96ee6c80c33a4313aba9cb07ce59b8f61f51a1b\
resource_sampler.py       ab89f750d802bfb69299fa418aa3bf37c937aab63f3082b97f408cc8c3f77f92\
runner.py                 6e7db364f1ab55982f517428a5428e08edc5105acf86fbb8bacd2b31d40345a1