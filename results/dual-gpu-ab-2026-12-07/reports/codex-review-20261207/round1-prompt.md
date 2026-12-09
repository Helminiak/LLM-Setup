You are an independent senior reviewer with read-only access to the files in ./inputs. Be adversarial and specific. Your job is to find defects, not to describe the files back to me.

Scope, in priority order:

1. manifest.json vs OWNER_DIRECTIVE_V3.md. This manifest is meant to be an immutable record of a frozen baseline. Report any field that contradicts the directive, any declared value the directive does not support, and any claim that a reader could NOT verify from the evidence in these files. Pay particular attention to: context/sampler/MTP/batch values, the "no artificial reasoning cap" claim given a proxy that overwrites reasoning_budget_tokens, the single-file artifact named "-00001-of-00002", and the distinction between "baseline designation" and "production acceptance".

2. verify.sh. Does it actually verify what manifest.json claims? Give concrete false-PASS paths and false-FAIL paths: e.g. what happens if /props returns a different model but the same n_ctx, if top_p is reported with float noise, if the lane is a different build, if the process is running the right files but the wrong argv (e.g. --repeat-penalty omitted on a rebuild), if awk/parse fails silently. Check the shell quoting and the `eval` of the python heredoc. Check the --rehash argument handling for both call forms.

3. rollback.sh and the rollback record in manifest.json. Is the rollback actually restorable from what is recorded, or does it depend on untracked state?

4. ENG05_hidden_test.py against ENG05_ledger.py. Verify the arithmetic by hand, especially the HALF-EVEN rounding expectations and the Fraction comparisons. Answer directly: is there any incorrect implementation that passes all assertions? Is there any correct implementation of the stated contract that FAILS an assertion? Is the "delivered module scores 0/24 by crashing" behaviour a defect in the grader (an exception aborting the run) rather than a graded result? State what the grader should do instead.

5. Methodology review of EXPERIMENT_QUEUE_20261207.md and CLOSE_RUNBOOK_20261207.md. Identify confounds, ordering effects, and places where the design would produce a result that cannot be interpreted: e.g. comparing arms across different cache warmth, different host memory pressure, different prompt lengths, non-interleaved controls, ranking on means without variance, or an admission gate whose thresholds were chosen after seeing the data. Also flag anything that silently changes the frozen configuration mid-interval.

Rules:
- Cite file and line or exact field for every finding.
- Severity: BLOCKER / MAJOR / MINOR.
- For each finding give the minimal concrete fix.
- Explicitly list the items you checked and found correct, one line each, so I know what was covered.
- If you cannot verify something from these files alone, say NOT VERIFIABLE and why.
- Do not propose new infrastructure or scope. Maximum ~1000 words. No preamble.
