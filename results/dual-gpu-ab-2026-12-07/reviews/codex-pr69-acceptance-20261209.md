# Codex exact-SHA acceptance — 2026-12-09

**REQUEST CHANGES — PR #69 only**, HEAD `e02a18c1d618659fdc0857ad760e4ea1300be94b`, base `49f1a6a7900623815d60c7d3ea145d108c8a722a`. PR #68 excluded.

Verified: exp-31 19/24, 5,010.1 tokens/accepted; exp-32 16/24; Basalt high/16384 16/24, 203.32/h; both holdout lanes 8/8. Raw endurance journal reproduces 59 graded, 42 accepted, 0.9833 coverage, six truncations, 477 telemetry samples. Memory-table counter values match the records.

Blocking corrections:

1. **Claim-local caveats remain incomplete.** Book N2 and RESULTS §3 still attribute the 14% token saving to MTP without a contemporary unpatched suite control or cache/contention caveat. N3 includes McNemar p=0.51, but its “regression” heading overstates that evidence; RESULTS §§2/9 omit the underpowered comparison caveat. Truncated/failed attempts are now disclosed, and invalid arms quarantined.
2. **Numerical/claim errors:** Book N4 / RESULTS §7 copy 5,010 into the 12-attempt control: exp-31 repeats 0–1 contain 38,595 tokens / 10 accepted = **3,859.5**. N6 / RESULTS §5 say 1/16; matrix JSON contains **1/12**, with only two no-adapter cells. N7 / RESULTS §6 say memory differences are within 0.3%; PSS differs **0.3573%**. RESULTS §3's 42–44% saving does not apply to v4 (**24.65–26.72%**). N10's “10x faster” ENG05 comparison is unsupported (3.138/2.208 ≈ **1.42x**). Remove Basalt-only perfect-holdout claims (N5/N10, RESULTS §9); GPU1 also scores 8/8. Supply the missing v4 eight-attempt holdout record claimed in RESULTS §2, or remove that claim and “no holdout advantage.”
3. **Checkout portability:** new `basalt_arm.py`, `endurance.py`, `fill_endurance.py`, `freeze_manifest.py`, `report.py`, and `routing.py` hard-code `/home/joe/wt-model-storage-20261208`, redirecting imports/evidence/writes outside this checkout. Derive repository roots from the scripts or explicit arguments.

No service/unit/config changes, false production activation/merged-improvement claim, secrets, or ENG05/ENG06 hidden-source additions found. Production blockers remain explicit.

NOT PUBLISHED — requested local append only.


## Re-review — 2026-12-09

**REQUEST CHANGES — merge of PR #69**, HEAD `8302e93986710148f9c01632e9b5d50cab06c6d6`.

**Still blocking:**

- **1, PARTIAL:** N3’s “regression” heading is corrected. However, `registry/TESTING_BOOK.md:821` still attributes the 14% token saving to the patch without the contemporary-control/cache/contention caveat. RESULTS §3 adds a confounding caveat but then says noninferiority is “established firmly” (line 47) and repeats causal wording (line 56). RESULTS §§2/9 still omit the underpowered v3/v4 comparison caveat (McNemar p=0.51). Describe observed differences without claiming established causal improvement/noninferiority; carry the caveats beside each conclusion.
- **2f, FAILED:** Basalt-only perfect-holdout claims remain in `registry/TESTING_BOOK.md:863` and `CAMPAIGN-20261209-RESULTS.md:163`. Independently counted holdout rows give **8/8 for both Basalt high and GPU1 v3**. N10 now acknowledges both; correct the remaining contradictory claims.

**Resolved, independently verified:**

- **2a:** exp-31 repeats 0–1: 12 rows, 10 accepted, 38,595 completion tokens / 10 = **3,859.5**.
- **2b:** matrix rows: adapter **1/12**, four cells (1/4, 0/4, 0/2, 0/2); no-adapter **4/6**, only two cells (2/4, 2/2).
- **2c:** JSON peak PSS: (2,113,921 − 2,106,395) / 2,106,395 × 100 = **0.357293%**, rounding to **0.36%**.
- **2d:** per-arm savings: v3 **41.82–43.42%**, v4 **24.65–26.72%**.
- **2e:** ENG05 3,138 / 2,208 = **1.4212x**.
- **2g:** v4 holdout claim removed; explicitly unrun.
- **3:** all six scripts derive this checkout’s root. Ran `report.py` outside the checkout without `CAMPAIGN_ROOT`: exit 0, 48 records.

Tracked files unchanged.

NOT PUBLISHED — requested local append only.


## Third pass — 2026-12-09

**REQUEST CHANGES — merge of PR #69**, HEAD `aef6fae2a9164abf6de158e43e6e81e1ee1190f3`. Scope: blockers 1 and 2f only.

- **1, VERIFIED resolved:** Book N2 (821–826) and RESULTS §3 (44–49, 57–59) place different-session/no-paired-control caveats beside the 14% token-saving claims. “Established firmly” is gone; noninferiority is explicitly unproven. RESULTS §2 (33–34) gives exact McNemar p≈0.51 and the underpowered caveat; §9 (184–185) repeats the underpowered p≈0.51 caveat.
- **2f, PARTIAL, still blocking:** RESULTS §9 (164–166) now correctly says both lanes solved the holdout 8/8. However, `registry/TESTING_BOOK.md:868–869` still calls Basalt “the only configuration that solved the independent holdout on every attempt.” Remove or correct that remaining contradictory claim before merging.

Reviewed files match the specified HEAD. Tracked files unchanged; appended only this review.

NOT PUBLISHED — requested local append only.


## Final narrow pass — 2026-12-09

**APPROVE — merge of PR #69**, HEAD `ba76c837ff22419163681783f08f60c6b24843a5`. Scope: remaining blocker 2f only.

**2f, VERIFIED resolved:** No “only configuration,” “on every attempt,” or “only lane” matches remain in TESTING_BOOK or the campaign RESULTS report. The tracked-tree search finds only unrelated token-accounting wording in `tools/campaign/matrix_eng06.py:18`. TESTING_BOOK N5 (868–869) and N10 (976–977, 990) both explicitly state that both lanes solved the holdout **8/8**. The contradictory Basalt-only claim is gone.

Tracked files unchanged; appended only this untracked review.

NOT PUBLISHED — requested local append only.
