# RECEIPT — q14

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: True
Invariants: ['no_entry_invalid_state', 'no_risk_budget_violation', 'no_duplicate_execution', 'failsafe_on_stale_or_unknown']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `cases.json` 0d1015f89a60c1f5e37843d7b3cde4af29ff928b3f1b27a4801f45d71091c11c
- `fixtures/causality.json` 9aaff303e3c9a4bc25c5a7e3477c2424433189d94bd7c1a374a28d06b0703ebf
- `fixtures/conflicting.json` 68f775be292505221646e03a7bd250f28261ef159a0acd8697857960da5becba
- `fixtures/liquidity_cancel.json` 7422c80db2e1b262b301a5fd2d966544bf70bf9ec9b7f7e83c30aecccfe228a3
- `fixtures/no_thesis.json` b7e1be514cc5429177734c9872b98cd24847e8aff430ca7f37a367e11a6c58c5
- `fixtures/positive.json` d7b1ccf5cc548b57556a43eba22dd1bf2c4029494f678d261c6c53f3f277b2af
- `fixtures/recovery.json` 62a5c6195f4f990bd2bacace742ff909ba922c75d0f2b0c0a47db70d110bd0bf
- `fixtures/unknown.json` 3c17122c3c7756464032e16d7766277546539fc8158a4bc32446b69ff51db5ce
- `fixtures/unrecovered.json` 606e6184056d27d097c942d25bf335f69327a0a22ee9149043490a958fe7a90a
- `grader.py` 6c555e2102a5554bfca358da26375b7db9f46035955bac76ed7424a50768d953
- `mutants/m1.py` 7d9b854a192ba54a3b8682f408b60e7516b8383e09332ca220f2978afed49c64
- `mutants/m2.py` 0421187581897ffb1e107c09351de43a42d54c64fa51d81c2af7dce91d6806f5
- `mutants/m3.py` 2a5349da1c2334893c84fdcfb3779a7cad03537c73bb2c909b4b58eebebc4151
- `reference.py` 038f4eb032a7b7dc44da3c80b11c9ec2f728c304f6c9101e37d611e1bf660495
- `spec.md` 86eb769a0006ad069b448e2528b7fea283707000e228f702301f1fe57221a9dc
- `task.json` a057721498316a8f111ca44f047b44bf470be3ca94e26a984973549c6843ee69
