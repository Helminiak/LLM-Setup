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
- `CITATIONS.json` efc8fa5a56de8cbd655531dd9dab4c76bd78a454bbeedf3717c398cfaedf6bfc
- `PROBES.json` 2963d370148cb6f21e68df0cbc0f58e5d0435ae0c35904913674a4a9e5658a69
- `__pycache__/grader.cpython-314.pyc` d3b845a4ef740c8c8ff07068764fcb8e8b44151dbad44d65497eb20f6c46e020
- `__pycache__/reference.cpython-314.pyc` 38eb77ac545463cb6056f4aa04c227fc8c70699d4bb26675ca3aff9d0ad7d641
- `alt_correct.py` 5257fa2eb47a07edbac879e35e5cc6c4d44a4d934a4f589ca3b6a9a256a4f848
- `cases.json` 73003b2f8b24957ad758ddcfd3c458b3cf1a45e894ec727db18cf48fb5f882b2
- `fixtures/duplicate_exact_age.json` 9a6c53ff3d428887f74ef95962899f1cb85c5b15338c6099effdba365dff34c4
- `fixtures/emergency_recovery.json` c19860bcf6a25715e186b0e95836fcf3bc3bfb7353f75cfeed38494f5579bc02
- `fixtures/fractional_then_same_side.json` a25dad95cc88a32b81732c2d8955273c5561f0e14d77d1ea672ac334981d660b
- `fixtures/inhibit_persists.json` 9ab4436b39157a9add3281f76f6cd1959e28bcc97655acde231730db0096b063
- `fixtures/realized_nonintegral_short.json` f8d80963445ec4a2220d581fd65947f6fb02987be3aedbee8be72ff628f7ffd1
- `fixtures/unknown_and_stale.json` 3c6df7f9d875acfc7cba492c768d61ac80116bb5283ad6557b3d92371e194698
- `fixtures/working_duplicate_ack.json` 483374474e7666ccb6ccf2128d81060c9db40a774503d9221c1c28d339eeca68
- `fixtures/working_zero_from_snapshot.json` 632ae2adaba7ad7d6a80ded4fdecb2547722cc73676cfdc103b9a72edc92ffa1
- `grader.py` 9e86aa6dae30e7b24ac1027da2a36fe44f8e3914ffcaa82c5d781badc2fcdec1
- `mutants/__pycache__/m4.cpython-314.pyc` b524032e5f88d09cde031951fcdd32e71b3b8addb112f4a349ae0aecf044e646
- `mutants/m1.py` f558455796238dc72828a776511a9f677d76d917b3608ba8db7125de834436fc
- `mutants/m2.py` 1b6fc2e7b51502b77e19b25a3a81f240274a239fa276d6966433768184876185
- `mutants/m3.py` 0be80b77e57ede6f424cd124678a81e302bab4453d130d5f16bab0c3da38a150
- `mutants/m4.py` a39700d3532dff447fbbfa012ad345b62f2e2e73f1a9aefff004ed2d322bf201
- `mutants/m5.py` dbb72ef59725ed4c3552fbdc06a248a4adbdc67865d0bcf1972402c2afe0aafa
- `mutants/m6.py` 1b66540740a0f0468a12ddb540ea8a63dc6e9c463c1cb1af74dd6dd372e152ae
- `mutants/m7.py` 2de0fdfb7a60607ae4dca185d6b5782c3e069d054b22864d092c8b9e6d03fba9
- `mutants/m8.py` 53b6c35872494e1b98a3274cf8fbe73947acc5245ce7391248e659e9f85468d9
- `mutants/m9.py` 6d38ec780be82f9e1a4352e249d639b6ba8442e6b22dba88f76a5df0fbe34f1a
- `reference.py` abd953794d8f8dd6706eea3c08f69caad013e2a737a5a1fee85f8e1bc611f18b
- `spec.md` e853107087c8a9c4077312a4b9be44e596df769d13cd19d45d1ec4d2e7fb1e4a
- `task.json` 5d15882bd43a56eb7f8598e85d0b55568475d2629aa673a4d96d952951af7c51
- `test_oracle_rejection.py` 20d18bf2bc9434f0c6f60f4cc68f62464bbdfe4d8560fd09ddb3b97902f2e08b
