# REQUEST CHANGES

Independent review of `e1e82764576c685deadb5394ddb02bd11f72e481` (`fix/campaign-harness-invalid`). CPU-only executions confirmed these blockers:

1. **The original defect remains.** `runner.py:268–276` classifies every nonzero grader exit as rejection. Actual ENG05 grading with its hidden suite absent returned `accepted=False`, `outcome="rejected"`, `grader_status="verified"`, and `REFUSED: hidden suite not pinned`. Hidden-suite authentication failures also occur in that subprocess. Introduce an explicit, structured infrastructure result; do not classify all nonzero exits alike.

2. **Model failures can disappear; retry infrastructure failures become rejections.** The blanket exception handler converts a candidate-induced `TimeoutExpired` into infrastructure-invalid. Reproduced with a sleeping numeric candidate and a bounded 0.15-second timeout. Conversely, executing `main()` with a genuine initial rejection and infrastructure-invalid escalation produced `accepted=False`, `accepted_via="failed_both"`, `outcome="rejected"` (`runner.py:500–514`). Preserve each attempt’s status and distinguish candidate execution limits from unavailable infrastructure.

3. **Provisioning lacks path containment.** Manifest entries containing `../` or absolute paths passed `--check`. With the unchanged manifest and a hidden destination directory symlinked outside an isolated checkout, provisioning wrote three files outside its root and exited 0 (`provision_hidden.py:68,96–101`). Reject escaping paths and symlinked destination components before reading/writing.

4. **Provisioning can falsely certify an incomplete/altered manifest.** Removing a missing suite’s pin yielded `10/10 verified`, exit 0. Editing a suite and its new manifest digest yielded `11/11 verified`. Authenticate and share the runtime’s committed manifest rather than introduce a second unchecked authority.

Summary arithmetic: checked rows behaved consistently: acceptance/rejection/infra with 10/20/900 tokens yielded requests=3, attempted=2, rate=0.5, tokens/accepted=30. However, infra also increments `errors`; adding one unchecked 40-token row leaves attempted=2 but changes rate to 0.3333 and tokens/accepted to 70. Define these populations explicitly.

All 11 pins match the baseline ref; restoration and 0600 creation passed. Existing/ref digest mismatches, missing ref, and short digest refused. Digest pinning is appropriate; the runtime’s existing authenticated manifest rejected the altered suite, so no new wrong-grader acceptance was demonstrated.

Reproduction: `/tmp/codex_harness_invalid_review_20261209.py`; evidence: corresponding `_evidence.json`. Tracked files unchanged.

NOT PUBLISHED — local review requested; no GitHub publication authorized.


## Second pass — REQUEST CHANGES

Reviewed HEAD `626bf51f365079a149078973aeac951b266f95e9`. Four blocking items remain:

1. **Candidate failures can masquerade as infrastructure** (`runner.py:301–304`). A numeric candidate printing `hidden suite not pinned` and returning 123 scores `RESULT: 0/8`, yet becomes `accepted=None, outcome=infra_invalid`. Raising `RuntimeError("GRADER UNAVAILABLE")` does likewise. Substring matching candidate-contaminated stdout/stderr cannot authenticate grader refusal. Use a trusted status channel outside candidate output.

2. **HEAD fallback still blesses altered pins** (`provision_hidden.py:40–58`). In an isolated repository with valid origin/main pins, committing an edited suite and replacement digest at HEAD yields `11/11 verified`, exit 0, despite origin/main differing. The runtime rejects that same suite: provisioning still authenticates a separate manifest. Inherited `GIT_DIR`/`GIT_WORK_TREE` can additionally authenticate an uncommitted manifest using another repository. Share runtime authority, sanitize Git environment, and refuse authoritative-ref mismatches.

3. **Aggregation populations remain incorrect** (`runner.py:398–422`). Acceptance/rejection/infra rows produce attempted=2, rate=0.5, tokens/accepted=30. Adding an unchecked 40-token row produces attempted=3, rate=0.3333, tokens/accepted=70. `decided` only excludes truncation; it includes `accepted=None`. Define graded, unchecked, truncated, and cost populations explicitly and apply them consistently.

4. **Nested symlink rejection is incomplete** (`provision_hidden.py:73–74`). Component checking resets to `ROOT/part` instead of accumulating parents. An ENG05/hidden symlink to another directory inside the checkout passes `--check` and provisioning writes through it. Walk actual cumulative components. The original outside-root symlink reproduction now refuses correctly.

Verified improvements: missing hidden suites become infrastructure-invalid; candidate timeouts remain rejection; escalation preserves infrastructure-invalid; ordinary uncommitted re-pinning and deleted entries refuse.

Re-ran `/tmp/codex_harness_invalid_review_20261209.py`; additional reproductions: `/tmp/codex_harness_invalid_secondpass_20261209.py`. Both corresponding `_evidence.json` files record results. CPU-only; tracked files unchanged.

NOT PUBLISHED — local append requested; no GitHub publication authorized.


## Third pass — REQUEST CHANGES

Reviewed `94709af373ef71b62569e83d67937ee9453f2f19`.

**Blocking: exit 78 is still candidate-controlled** (`runner.py:292`; `numeric_check.py:32,50–54`; `serialize_check.py:25,43`). Ordinary wrong-answer branches return 1, but these graders import/call candidates in their own process. `except Exception` does not catch `SystemExit`. Reproduced `def round_half_even(v,p): sys.exit(78)` and `def canonical(records): sys.exit(78)`: raw grader status 78 becomes `accepted=None, outcome=infra_invalid`. Import-time exit, `os._exit(78)`, and exit 334 (truncated to 78) also reproduce. Indirectly, returning an object whose `__str__` raises `SystemExit(78)` terminates numeric grading during formatting. These are candidate failures with available infrastructure. A 123-token failing attempt consequently reports attempted=0 and completion_tokens=0.

Reserve infrastructure status for a trusted parent/preflight outside candidate execution; run candidates in children and normalize their exit statuses, including 78, to rejection. Catching `SystemExit` alone misses `os._exit`.

The other fixes pass: substring spoofs reject; committed re-pinning and inherited Git overrides refuse; unchecked rows preserve rate=0.5 and tokens/accepted=30; nested symlinks refuse without writing.

Both requested scripts reran. Second-pass script completed; first-pass script stops at FileNotFoundError after the expected unpublished-pin refusal. Its remaining checks completed using a disposable published-pin fixture. Publish → fetch → provision is acceptable production ordering, but blocks premerge provisioning and historical/offline checkouts lacking matching origin/main pins; retain an isolated premerge verification workflow.

Reproduction/evidence: `/tmp/codex_harness_invalid_thirdpass_20261209.py` and corresponding `_evidence.json`; published-fixture results: corresponding `_published_fixture.json`. CPU-only; tracked files unchanged.

NOT PUBLISHED — local append requested.


## Fourth pass — REQUEST CHANGES

Reviewed `1037b2f86432e74fbee82f9e551e4d5f90a9f0cd`. Three confirmed blockers:

1. **Wrong root** (`runner.py:288`): preflight resolves suites under `tools/results/...`, whereas graders use checkout-root `results/...`. In a disposable checkout, the authentic ENG05 suite verifies `(True, "pinned")`, but runner preflight refuses it as unlisted. Provisioned ENG05/06 cannot run.

2. **Incomplete, substring-based dispatch** (`runner.py:262–281`): REAL02/03/04 also require hidden suites but bypass preflight. With suites absent, all three become `rejected, grader_status=verified`. An ENG05 command using `${FOURTH_GRADER}` likewise bypasses detection after environment expansion. Conversely, an unrelated `eng05_grade.py` argument makes numeric grading infrastructure-invalid. Resolve and authenticate the actual grader argv first, then map every suite-dependent grader.

3. **Function collision** (`runner.py:107,268,507`): the new `preflight(chk)` replaces lane preflight. Actual `--spec ... --dry-run` crashes with `TypeError: preflight() got an unexpected keyword argument 'allow_locked'`. Separate the functions; preserve lane authorization checks.

Candidate exits/output cannot enter the parent preflight; canonical refusal precedes candidate materialization. The path map is not itself a digest bypass: `hidden_pin.verify` authenticates the manifest and hashes suite bytes; altered bytes refuse.

Requested third-pass script reran: exit attacks reject; published-pin fixture passes; original subprobe retains its known unpublished-pin failure. Additional reproduction/evidence: `/tmp/codex_harness_invalid_fourthpass_20261209.py` and corresponding `_evidence.json`. Tracked files unchanged.

NOT PUBLISHED — local append requested.


## Fifth pass — APPROVE

Reviewed `1b2b2527e64a9a91ebcb9ff3785843443f89ac61`. No remaining blocker found in the requested scope.

All five suite-dependent graders are mapped. Missing or altered suites produce `infra_invalid` before candidate materialization; authentic baseline suites pass preflight. Quoted commands, `${FIFTH_GRADER}` expansion, normalized paths and absolute paths remain gated. Every other manifest-listed script passes suite preflight with suite-grader names in unrelated arguments; actual numeric execution remains a model rejection.

The three-level root resolves correctly in the linked worktree and an isolated checkout pinned to the reviewed commit, with processes launched from both checkout root and `tools/campaign`. All five restored suites pass from both fixture directories. Dry-run reaches lane authorization and refuses without TypeError.

The requested fourth-pass script was rerun; its obsolete `preflight(chk)` calls stop at lane authorization. An adapted copy updates those calls and supplies the authenticated grader files its fixture now requires; it passes.

HEAD advanced during review to `1c2a964` (only a regression-test addition); reviewed runtime files are identical. Independent exact-revision matrix: `/tmp/codex_harness_invalid_fifthpass_20261209.py`, corresponding `_evidence.json` (PASS).

Tracked files unchanged.

NOT PUBLISHED — local append requested.
