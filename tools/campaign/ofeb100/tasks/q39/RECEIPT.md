# RECEIPT — q39

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: True
Invariants: ['failsafe_on_stale_or_unknown', 'deterministic_limits']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `CITATIONS.json` c7f604a759a3d8527e62b061c236cccf60339e602c59401623d19665bfed88ef
- `PROBES.json` 2931a747714e7c6f842f9c2fd5f45521a88a6cefc7b7c4325ecdb32564db852b
- `alt_correct.py` 0049b69b20a62312af7f493518c0d0cdeba457966461b1c20d7260931edc1e90
- `cases.json` a3be4b85b90bb42cfc199a0027e079fd8ebddcda0e2f1c8fe2d1bc0a47cc40d2
- `fixtures/empty_observed_runs.json` 3dcd4b0c7ea160f6b57d30a07b06dbdcd68da41b7997eefacb5e554a9d0a9ead
- `fixtures/first_witness_wins.json` 6f46e7fcc1465008df7e020caee37aefb520ca79c6acb1867cc46cd71840105d
- `fixtures/inclusive_boundary_divergence.json` 468b33a2fef062b27eb15aa262a1b3aa0d9527ac01b964f05b4774971c5e940e
- `fixtures/interior_divergence.json` 9ef51e3898d26c5a648319df6459f024dab5d1f4b34a69e39261cfc977e38fff
- `fixtures/no_witness_no_fault.json` 7eaf3dfd1c1c39d5c4a135a5bc50fa9bd7d4979a34f8e457b38b6faff38de837
- `fixtures/overlapping_rules_first_match.json` 9307fa7d88ce69e8ceae46a1d924bf5d1e44cee0a7a47671f60c8d9a18929237
- `grader.py` 7e6eef16af9f0b9cf408e1315f4045f74b3378b7eeced92d5b569803beae95e8
- `mutants/m1.py` 784ec79168f4f3c0cae6ad043ff1e48bf31db1179ca174e1aa53c6de13ebdc3d
- `mutants/m2.py` 2223610a0e17975bf9b4cb7e4f8ca99ef7278c1e4fcd1a4ba0e9b8da57daff37
- `mutants/m3.py` c64212f0a0572ea42cb720d23d7bdde911b5041bef31079c50fe90fdcbb91cab
- `mutants/m4_empty_record_diverges.py` 2edd5feb08b19fe097e278fba1948934cad282f2cb9a94e5a2d6aa201185ce71
- `mutants/m5_last_rule_wins.py` 438e0aa7fbcfe6ce4888e16cdc79cb4a59d049b865148a1c4477d2f25adab9cd
- `reference.py` b1584d7a3f9b4d5f10dc22ec3c3e2ee214bcb4d4d5b5ef05e79d8dade50c6d5c
- `spec.md` dbf481791a19ceaa260dd156f5ac4072f54ef08b881fb862f59ed8d2df5e42c3
- `task.json` a52771873a04fcc88f9baf1a2d4d0a50fef0860654fddd858fa4a30162600355
