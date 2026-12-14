# RECEIPT — q28

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: True
Invariants: ['no_duplicate_execution', 'position_reconciliation', 'failsafe_on_stale_or_unknown', 'emergency_inhibition']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `__pycache__/grader.cpython-314.pyc` 1481d2ff66de78f2272bd459311e49f3c6fd517b47b373fcf5868c34ba6f2edb
- `__pycache__/reference.cpython-314.pyc` e563e226fadcf2702734c3c96c18dc12f874e6a4e0de1b4287ab9666166daee0
- `alt_correct.py` 5f6e616a508eb3cfd1f12a0e2cbbfdfa82ab533d76ee5c7e768ce987c1d53917
- `cases.json` 4827cda1676b7a697f7aed2f94cb0d18e2931df0bf46d8423487d4c3055933ad
- `fixtures/emergency_recovery.json` c19860bcf6a25715e186b0e95836fcf3bc3bfb7353f75cfeed38494f5579bc02
- `fixtures/fractional_then_same_side.json` a25dad95cc88a32b81732c2d8955273c5561f0e14d77d1ea672ac334981d660b
- `fixtures/inhibit_persists.json` 9ab4436b39157a9add3281f76f6cd1959e28bcc97655acde231730db0096b063
- `fixtures/realized_nonintegral_short.json` c3db430fce20b59603db555c6cf92e087e201eb498360a9c8b492f7426c3d62b
- `fixtures/unknown_and_stale.json` 3c6df7f9d875acfc7cba492c768d61ac80116bb5283ad6557b3d92371e194698
- `fixtures/working_duplicate_ack.json` 483374474e7666ccb6ccf2128d81060c9db40a774503d9221c1c28d339eeca68
- `grader.py` e3748cbacc61cb41bfcd1688bb766c7994fc7fd79e58b704b40b5eadc7dfae1c
- `mutants/__pycache__/m4.cpython-314.pyc` b524032e5f88d09cde031951fcdd32e71b3b8addb112f4a349ae0aecf044e646
- `mutants/m1.py` f558455796238dc72828a776511a9f677d76d917b3608ba8db7125de834436fc
- `mutants/m2.py` 1b6fc2e7b51502b77e19b25a3a81f240274a239fa276d6966433768184876185
- `mutants/m3.py` 0be80b77e57ede6f424cd124678a81e302bab4453d130d5f16bab0c3da38a150
- `mutants/m4.py` a39700d3532dff447fbbfa012ad345b62f2e2e73f1a9aefff004ed2d322bf201
- `mutants/m5.py` dbb72ef59725ed4c3552fbdc06a248a4adbdc67865d0bcf1972402c2afe0aafa
- `reference.py` b6ee4ad3c968241cfd4e00833e84094163e780a34ea0084371123659a770208c
- `spec.md` ea7a33ea14afff1652244803966ea6e18af455059ccae5e7a438cc60741fbd3b
- `task.json` 29e2d3cc0b7cc96f1e6b9a4c8fe132e8346032a2c805e25c70aa62d2f996ddb5
- `test_oracle_rejection.py` 20d18bf2bc9434f0c6f60f4cc68f62464bbdfe4d8560fd09ddb3b97902f2e08b
