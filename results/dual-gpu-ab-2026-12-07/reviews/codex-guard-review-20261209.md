Independent review — 2026-12-09
Branch: fix/handover-guard-and-baseline-20261209; HEAD: 3d19e1b; includes uncommitted proposal.

**Decision: REQUEST CHANGES. I would not approve this proposal as written; activation is not approved.**

1. **HIGH — Binding changes need no renewed evidence.** In `handover_guard.py:64–88,394–416`, lanes.json is outside the manifest digest. Memory-only reproduction: an unchanged handover marker refused a restarted second lane (rc=1); reducing LANES to the first lane authorized that same marker (rc=0). The resolver permits one lane. ACTIVE can also select another manifest/unit set, unlike the hardcoded gate. Bind the complete unit/port mapping into acknowledged evidence. Mode relaxation creates a distinct configuration-redirection path without editing protected marker/acceptance/directive files; their checks do not authenticate configuration. However, here bindings are 0664 and guard code 0775, both joe-owned: a principal with equivalent checkout write access could already replace the guard. This is not an additional privilege for that principal; the comment's claim requires matching ACL/directory permissions, not merely “repo writable.”

2. **HIGH — Release validation does not enforce the authoritative mapping.** At `handover_guard.py:312`, marker-supplied units override LANES; the fallback still maps only port 18997 to LANES[0]. For 002's port 19297 it selects LANES[1], incorrectly checking GPU1 twice. Memory-only reproduction authorized a release while querying only an unrelated inactive unit. This override predates the patch, but undermines its new mapping contract. Require exact port-to-unit equality and check every configured unit.

3. **MEDIUM — Candidate evidence is incomplete/misleading.** The cited exp-31, exp-38, owner directive, campaign report and endurance summary are absent here; performance, patch provenance and four-hour qualification therefore remain UNVERIFIED. `002/manifest.json:71` labels 32 hex characters as SHA-256, versus 001's full 64-character digest. Line 105 calls an adapter-enabled M12 comparison “BASE-GSQ-001,” whose manifest explicitly has no adapter. Line 117's deletion-only “restores ... exactly” claim omits service/config restoration. Production acceptance is clearly withheld; retain that wording and avoid presenting qualification as established.

4. **MEDIUM — Activation prerequisites omit concrete integration work.** Changing ACTIVE does not redirect 001's verifier: it reads its adjacent manifest. 002 lacks configuration/service/documented_modes, artifact sizes and runtime.binary required by that verifier; adapter identity/scale also need verification. Align launch/rollback units, ports, wrapper location and lanes.json, and archive rollback dependencies. Postrun acceptance still hardcodes 18997/18999, old model expectations and BASE-GSQ-001 labels. Require a fresh secure handover/release marker bound to finalized evidence, not merely an acceptance file and ACTIVE edit.

5. **LOW — Coverage overclaims.** The shipped-file equality test passes with matching hardcoded constants; helper exception tests do not exercise import/CLI/wrapper exits. Missing: duplicate-unit and release-mapping tests. Independently fault-injected missing ACTIVE/manifest/lanes: import/check/status each exit 2; wrapper's pinned exec propagates this. Already-imported modules cache bindings. Malformed schemas can instead raise uncaught TypeError.

Validation: memory-only checks; 19/19 MANIFEST.sha256 entries match; wrapper syntax valid. Disk-writing suites not run. Tracked files untouched.

NOT PUBLISHED — user authorized only this local review file.


Delta re-review — 2026-12-09
Branch: fix/handover-guard-and-baseline-20261209; HEAD: 3d19e1b; uncommitted proposal reviewed.

**Decision: REQUEST CHANGES for the PROPOSAL. HIGH-1 remains partially open; HIGH-2 is closed. Activation is not approved.**

1. **HIGH-1 — Still blocking.** `validate_release` now requires all three `baseline_binding` fields to equal the resolved ACTIVE binding. However, `validate` dispatches only release records there (line 373); the supervisor-acknowledgement path (lines 413–446) still checks only the manifest digest and iterates current `LANES`, ignoring `baseline_binding`. The original lane-removal bypass survives. Memory-only reproduction with an unchanged secure acknowledgement: restarted second unit + full map returned 1; reducing the map to the first unit, with a changed binding digest, returned 0. No source was altered. Require binding validation on BOTH authority paths, with acknowledgement regression coverage.

2. **HIGH-2 — Closed in implementation.** Exact expected-port coverage, `PORT_TO_UNIT` lookup, unknown-port refusal and contradictory-unit refusal ensure a successful release checks every configured unit; omitted unit names use the authoritative mapping.

3. **Regression sensitivity, reasoned without reverting code:** removing release binding enforcement makes the missing-binding, wrong-lanes-digest and wrong-baseline tests authorize and fail. Restoring marker-supplied unit selection makes the contradictory-unit test authorize and fail. Coverage remains incomplete: all successful fixture entries supply units, so reverting only the omitted-unit fallback to the old positional expression escapes detection. Unknown-port rejection also follows from the existing exact-port-set check. The baseline suite tests duplicate ports, but contains no duplicate-unit case despite the summary claim. These gaps do not negate the implemented HIGH-2 fix.

4. **Other deltas:** corrected engine digest matches the local binary; adapter-comparison and rollback wording are corrected. Expanded prerequisites address the prior proposal-documentation concern. Candidate qualification evidence remains independently unverified; activation also needs the release writer's hardcoded 001 manifest/units adapted.

Validation: 43/43 tests PASS; 20/20 manifest entries match; git diff --check clean. Tracked files unchanged by this review. Remaining proposal blocker: HIGH-1 above.

NOT PUBLISHED — authorized local review append only.


Exact-SHA re-review — 2026-12-09
Reviewed committed tree: 26e2bfe881f90dc7f34975d6073b59462d6e9285 (isolated git archive).

**Decision: APPROVE as a PROPOSAL. HIGH-1 is CLOSED. This change does not weaken the gate. Activation is not approved.**

1. Both authority paths call `binding_reasons()`, requiring matching baseline, manifest SHA-256 and lanes SHA-256. Fresh guard loads reject unchanged authority after trimming `lanes.json` or changing the manifest, including when record claims are also trimmed. Acknowledgements require the exact configured unit set and validate every generation. Releases require exact port coverage and use `PORT_TO_UNIT`; contradictory unit names fail. Omitting an entire lane fails. Omitting only a release entry's optional `unit` field can legitimately pass: the authoritative mapping still selects and checks every unit. Independently verified both units are queried and either active unit causes refusal.

2. HIGH-1 regression: `BindingOnAcknowledgement.test_wrong_lanes_digest_refused` asserts rc=1 when the acknowledgement's lanes digest differs from the active binding. Removing acknowledgement binding validation in the disposable copy produces two failures (that test and `test_missing_binding_refused`); removing release binding validation produces three failures. Thus the binding fix is regression-sensitive. Nonblocking coverage caveat: `Release.test_omitted_unit_uses_the_binding_not_position` asserts only success with both mocked units inactive; restoring the old positional fallback still passes all 48 tests. It should assert queried units or make the skipped unit active.

3. No further proposal blocker found. Candidate qualification remains independently unverified. Before activation, complete the documented integration/acceptance prerequisites and adapt the release writer's still-hardcoded 001 manifest, units and ports; emitting `baseline_binding` alone does not complete that adaptation.

Validation: committed archive 48/48 tests PASS; 26 additional isolated checks across 001/002 PASS; 20/20 MANIFEST.sha256 entries match. Only this review append changed in the worktree.

NOT PUBLISHED — authorized local review append only.
