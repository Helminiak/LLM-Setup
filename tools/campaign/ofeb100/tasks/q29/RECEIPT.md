# RECEIPT — q29

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: True
Invariants: ['position_reconciliation', 'no_duplicate_execution', 'failsafe_on_stale_or_unknown']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `CITATIONS.json` 0f0042b9fe05f044c7a2c289d29530de2f3f1d5451286fd50c3ec8bc5f4582f3
- `PROBES.json` 6fe26a0399a99318b59755c2e0d85f41170be113c859b38c2ed76afbf3e41516
- `__pycache__/alt_correct.cpython-314.pyc` 9dd0e36aa56431b3daa74e4580ed81d1c6fcf01ca470a577d9f7fc07e1b5ca45
- `__pycache__/reference.cpython-314.pyc` e4e9f41643b6fe551a71e59793fc9fa5fc0bd2c87fe661ba89e58fe05ebdf0ef
- `alt_correct.py` a1c365b1c408f538078e1e1c8f3c397e2b1878fc6b7a11aa53803243dbbf0392
- `cases.json` e9652ce59aa7b9f45268b549cefb4a454f7ca5f7109270fd76006118d6971431
- `fixtures/scenarios.json` 42c414ee7e68890a69c33397529c745c3f329ccd47b1c82e3ede47460905d8ab
- `grader.py` 408268aacad2811f9f98c2fc0059d2d57282e06a04f5908ab498c9262c62a3f1
- `mutants/m1.py` ea41622404ffccc91bdd40b6b1857762d7e639f007cf162b9346b35c48f89540
- `mutants/m10_dedupe_before_visibility.py` 517d6504b057124153971f0d9956a1c98f45881a6530ee1528f226e638de7f88
- `mutants/m2.py` 2eaa64ec77a5eefeab0be1f9c1dae814d92b75b76e0135f665e2517ebda8450a
- `mutants/m3.py` 1ce923afa8a2a5355ddaeb7c05e4518b1f2d7b2e3c647f650842e45028f58be2
- `mutants/m4_zero_leaves_kept.py` 53882276cf68552a773f34642a4e725ff3ddcbdb5736f74a06e84bcfe70e57b4
- `mutants/m5_halt_clears_reconciliation.py` f1785398771d7e260bd60d9303aa7636412ef7e65d9946ab2d56527af6ca9afc
- `mutants/m6_fill_delivery_order.py` 56ff6f4a74a8ef61e5a2168b9801197e57f8c1080fdbf2a067d1ef6eb7b044ed
- `mutants/m7_avg_not_reduced.py` 5a2ae5cdca6152f2df189c5ec331236424a7147439a5c1b6e3f56960a4cf8fa8
- `mutants/m8_refresh_side_only.py` 969a052c741eea402234329d6375acc62c260db614028af408b9b9ca66800ebb
- `mutants/m9_refresh_leaves_only.py` 4473df44a9acc0575a550e711c289e953dc8b57e0c24b77d6a57a7d85ad3a8a0
- `reference.py` e9042105daa3059b1fdba846e4d4ce3781f5e08592307c6d1ec6bc4c2ac67000
- `spec.md` 585c1f5ef3188f4e7a3e99c21fe6c3a68dcc61ba36ccca1fe5160cdb8faf9442
- `task.json` a695c366b8de6948b0ed70ae2b61861b410e4206687594e00b423549ee480cfb
