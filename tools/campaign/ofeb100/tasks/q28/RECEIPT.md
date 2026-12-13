# RECEIPT — q28

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: True
Invariants: ['no_duplicate_execution', 'position_reconciliation', 'failsafe_on_stale_or_unknown', 'emergency_inhibition']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `__pycache__/reference.cpython-314.pyc` e563e226fadcf2702734c3c96c18dc12f874e6a4e0de1b4287ab9666166daee0
- `alt_correct.py` 5f6e616a508eb3cfd1f12a0e2cbbfdfa82ab533d76ee5c7e768ce987c1d53917
- `cases.json` 739266a2a5f73b68d3ff5bbb4e6f8bb321bb671cb45f9f1ae862117b4f1db572
- `fixtures/emergency_recovery.json` c19860bcf6a25715e186b0e95836fcf3bc3bfb7353f75cfeed38494f5579bc02
- `fixtures/inhibit_persists.json` 9ab4436b39157a9add3281f76f6cd1959e28bcc97655acde231730db0096b063
- `fixtures/realized_nonintegral_short.json` c3db430fce20b59603db555c6cf92e087e201eb498360a9c8b492f7426c3d62b
- `fixtures/unknown_and_stale.json` 3c6df7f9d875acfc7cba492c768d61ac80116bb5283ad6557b3d92371e194698
- `fixtures/working_duplicate_ack.json` 483374474e7666ccb6ccf2128d81060c9db40a774503d9221c1c28d339eeca68
- `grader.py` 4b591ab38b13fc944c26b3c01dbb81c2a2b354d23d64ebfeb9c896b3b7a96b88
- `mutants/__pycache__/m4.cpython-314.pyc` b524032e5f88d09cde031951fcdd32e71b3b8addb112f4a349ae0aecf044e646
- `mutants/m1.py` 2e4b182900a69ad3911f930e5e37a2af5da8d535700872174229a87078605657
- `mutants/m2.py` 20aaafee766bb1ba0177ced19190a443843c02abd652882fe71f4cc0f82659e4
- `mutants/m3.py` 2e6d13cb5220253f09459ad3c6587a1a8cb40a52f7de5e7b5dc33c778346d3c6
- `mutants/m4.py` fdd0147fbc3141369839ce8ac7bcf6bc3a711f3b27c45279b18cbb6ee44ff145
- `reference.py` eea80f24e5468e26f4370d3e3c2efc3e484c78109106a34ff86f8af81c635132
- `spec.md` 69e258133a710dcc9aba40c8d85b1bf25630cc72efa17c552a26b318d8cd94a7
- `task.json` fc0451998dc96c333e65f88199a19299ceffc3c11b3e3d06cd4058ce6f7aaa6c
