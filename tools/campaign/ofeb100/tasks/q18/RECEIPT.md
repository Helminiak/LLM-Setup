# RECEIPT — q18

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: False
Invariants: ['causal_snapshot', 'queue_priority', 'stop_first', 'net_accounting']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `__pycache__/grader.cpython-314.pyc` 2edd503cbc2d568a674038859ee8068f00870c1fe0087bd048b99a8d83d156c8
- `__pycache__/reference.cpython-314.pyc` 643cb357e2a3a02b07579fca17cd9286f4e0e4b392d65b442f683aa962ffc5c3
- `alt_correct.py` 10697b4e837b5e03954dd8617fbd97b00b8ee0781dccf35f200f5762d80e31d6
- `cases.json` dff28c1d22a75718fa7ce0813bc04a578a0060e4c172d1f8ae45710b0ed6a62c
- `fixtures/barrier_boundary.json` af2cc52f8d224c132ed73d72e7d617f7ec38533923e19d9cc2aac322998a8a88
- `fixtures/duplicate_print_and_future_seq.json` cb80d3acd010c0c1cb8a473636b3b82a773da4c7becc04a6f3e1d89e9c007d86
- `fixtures/end_ns_boundary.json` 4b3a68ac88435b9d4168ad4c56a10ef1ea2f084fbca679ed89614651f004bbb6
- `fixtures/inactive_or_unattributed.json` 283fe25d6fc9c2ab8ebc47cf1abe1144a9a299861d3752be516f3e602887df4d
- `fixtures/long_partial_target.json` ef1dea5bccf5066cd40703d3d40df91333c9ed319813ac2eac0417bc2dde2b7c
- `fixtures/missing_then_recovered.json` 80b8fcd5401e8db9cd5a50f46557a9b6ff6f7e64e64fdec35ce2931eb2affef2
- `fixtures/net_boundary.json` a08404208bc5597118539a4c39bcfbbcc3ae8ab913d01823f5e05fe6d269db4f
- `fixtures/no_closed.json` 4b6bad43efa8a64881306b5295a6ea071722998fdb07cc406220086a54a0be98
- `fixtures/no_exit_before_cancel.json` 387759fbab6c443fdd6257799be147cf66c32e665cffa2690b6a471c416804f8
- `fixtures/queue_boundary.json` c68d2a41edd7ce2a13a1ff3bc73b614f7ce7d3f36a3dffd77f2ae19a7cd45955
- `fixtures/revision_boundary.json` 378b4251dde2a78a5c9010849cf7e547d3d9ccce2b7fa33317f65e9bb8ec2830
- `fixtures/revision_highest.json` bfded8e8e61204ada7ad36c239df597d5c7615aeab951c3862df83f29cca6e0a
- `fixtures/risk_stop12.json` 4c49e2764c81014506b6cde598f235c3463caeef634d1d0cf346093394d7cc50
- `fixtures/short_cap_and_timeout.json` 6b4d3a9b2f1f2471784f629e27998c7083e59961676170be1457fa184bea51dd
- `fixtures/short_tie_and_cost_loss.json` f628a5fa4cec5b0b441e0ac3f3e6d42c6f486a9266d37496d3c0d3bbca80c75f
- `fixtures/target_before_stop.json` 9102420404fffe5155f7ba8b76d32b1fb924126a0497b0098a8c28971b478b22
- `grader.py` 6d3a7d12bfb1e5d5046eff9ae62125cbf99818c22d344519fc42795470125d15
- `mutants/m1.py` 5473fb69ca8788ea46e1c89883d965d5208c0f98f586d62d9df5aea2b5aaf843
- `mutants/m10.py` 345534369231ebc4b07026d27215840591ec0704cfc31d26ec420ebb126ed13c
- `mutants/m11.py` 7289fe0eff7d90dcc241b7d0423527a59e0d5f58d0a11230b81e68661bb41ba6
- `mutants/m12.py` 71c0ad9d772d68b160ad60670b0f8c9ded4f3d4e9c904544443a1ec84f318d60
- `mutants/m2.py` cf56e8fb70901be1de1ce839f105453d6193879fa43d0dc3c61c29d1b4a78208
- `mutants/m3.py` 79231b3b4292a25dd4a260d665b22689d73d043dfdbebc50c18ccea4aa10335e
- `mutants/m4.py` e44f39e15dba82242c743e3de8e5de5034bb99ba5de3d9321fc250c2c2b52276
- `mutants/m5.py` 3e8ef0a3078aab309158ac0940b23c661ac754c00b9cc07354f52372dd2c6027
- `mutants/m6.py` ef4803847492f235ab03c3a391f17231935a08bd03a41c355d0655a4a91167a8
- `mutants/m7.py` 19ae690583196b0ff7a0092808f400b5f677ee78ae0138a2da168663b9eea1c1
- `mutants/m8.py` 14f77bf25a62bddef9d34696b568572fb6ca8af7ce2abb54bf4cf612210b1189
- `mutants/m9.py` 0083aa2c618a70cec55a1c135d4aa032f86b1e1965ffd220d1088a51dfb754f4
- `reference.py` 511007d6aaf12284dceae7ba8d8b5d6425cbd51831f36fc0ee91b0b95ad6402c
- `spec.md` 4cb547694f0d15a7c17693b696c9a92df6f3c7a84f9c1ea957a2e756e0970414
- `task.json` 64384ae9f90b78729b90031a8c02b595438d81a29555f12639b45ef5a304ee24
