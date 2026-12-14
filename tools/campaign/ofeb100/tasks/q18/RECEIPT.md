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
- `PROBES.json` 7291d51f2fb1ad3da937e8001e71c2e55dc466b65da77aa99e675b07d948d5fa
- `__pycache__/alt_correct.cpython-314.pyc` bb9b7d33e1a094574a1e8d4338a1fd51c6a97186ac719842be9112e5645a6dce
- `__pycache__/grader.cpython-314.pyc` 2edd503cbc2d568a674038859ee8068f00870c1fe0087bd048b99a8d83d156c8
- `__pycache__/reference.cpython-314.pyc` 04d31e92c4208b83b4511cf012dbfe518b563c15c134f3d059311cb3baab434a
- `alt_correct.py` 10697b4e837b5e03954dd8617fbd97b00b8ee0781dccf35f200f5762d80e31d6
- `cases.json` 5b016fd97d892a8bc16dea8771804ee87eb2e695a7bfda909a930061105a1b17
- `fixtures/barrier_boundary.json` af2cc52f8d224c132ed73d72e7d617f7ec38533923e19d9cc2aac322998a8a88
- `fixtures/duplicate_print_and_future_seq.json` cb80d3acd010c0c1cb8a473636b3b82a773da4c7becc04a6f3e1d89e9c007d86
- `fixtures/end_ns_boundary.json` 2da56623347e58bb2733d22b6e37f63757e880044e25426aa4f79ef43dce2c48
- `fixtures/gap_after_exit.json` c13c6be2af6b9576604af2377a2b5c2c73fa6965f5a5264891c0cd4d7633eb29
- `fixtures/inactive_or_unattributed.json` 283fe25d6fc9c2ab8ebc47cf1abe1144a9a299861d3752be516f3e602887df4d
- `fixtures/long_partial_target.json` ef1dea5bccf5066cd40703d3d40df91333c9ed319813ac2eac0417bc2dde2b7c
- `fixtures/missing_then_recovered.json` 80b8fcd5401e8db9cd5a50f46557a9b6ff6f7e64e64fdec35ce2931eb2affef2
- `fixtures/net_boundary.json` a08404208bc5597118539a4c39bcfbbcc3ae8ab913d01823f5e05fe6d269db4f
- `fixtures/no_closed.json` 4b6bad43efa8a64881306b5295a6ea071722998fdb07cc406220086a54a0be98
- `fixtures/no_exit_before_cancel.json` 387759fbab6c443fdd6257799be147cf66c32e665cffa2690b6a471c416804f8
- `fixtures/queue_boundary.json` c68d2a41edd7ce2a13a1ff3bc73b614f7ce7d3f36a3dffd77f2ae19a7cd45955
- `fixtures/revision_boundary.json` 378b4251dde2a78a5c9010849cf7e547d3d9ccce2b7fa33317f65e9bb8ec2830
- `fixtures/revision_highest.json` bfded8e8e61204ada7ad36c239df597d5c7615aeab951c3862df83f29cca6e0a
- `fixtures/risk_stop12.json` 9c64264c0d731bbd17ed85217e83e9285559fb292c24aca66334d5ad88220c7d
- `fixtures/short_cap_and_timeout.json` 6b4d3a9b2f1f2471784f629e27998c7083e59961676170be1457fa184bea51dd
- `fixtures/short_tie_and_cost_loss.json` f628a5fa4cec5b0b441e0ac3f3e6d42c6f486a9266d37496d3c0d3bbca80c75f
- `fixtures/target_before_stop.json` 9102420404fffe5155f7ba8b76d32b1fb924126a0497b0098a8c28971b478b22
- `grader.py` 6d3a7d12bfb1e5d5046eff9ae62125cbf99818c22d344519fc42795470125d15
- `mutants/__pycache__/m1.cpython-314.pyc` 616f5a1183eba49cb8adb139acf2463f252486a4bcd2abf793c5272d10432317
- `mutants/__pycache__/m10.cpython-314.pyc` 7effd632fd5fb1aaadb97ed454907c521623873d254e985b4d5868abddc35bce
- `mutants/__pycache__/m11.cpython-314.pyc` 3532c129526dbeca2611095c12155a20f031c1abdb4e200761fac62ca8f94bd4
- `mutants/__pycache__/m12.cpython-314.pyc` aca4ca60d9b6ddf912ccf11c31aa9826bf485b801df10f03b16a02df1596eb76
- `mutants/__pycache__/m13.cpython-314.pyc` a60944a585b791d005aec25c0a33868b45eea9123015c5bb843347c975a5d0bc
- `mutants/__pycache__/m14.cpython-314.pyc` 487d8f95a28f133a01c9909df30cbe02889bd45598dbe22189e19fb6668055b5
- `mutants/__pycache__/m15.cpython-314.pyc` c5414a28ce0c51a4253795bdbfb4dcbfa8ae4e9a0261931367ae1d07602e7652
- `mutants/__pycache__/m2.cpython-314.pyc` c612e2107a75b3bdd3bb8c1284365b9bbb14bc522de5ad53d766d6b5118e9e28
- `mutants/__pycache__/m3.cpython-314.pyc` d5e9d0fc748eb367622222c14ea9b5809b099983f0be09b9f8dabb5342fa120f
- `mutants/__pycache__/m4.cpython-314.pyc` 0f3c36a2905d08ff027741e483409cff5664b1df11de4b7650d8ec109ad19f3a
- `mutants/__pycache__/m5.cpython-314.pyc` 408704d27117465b3f025c0ecdb6edd8a4e7b32d0e60f69e30b35e4eabfed0ea
- `mutants/__pycache__/m6.cpython-314.pyc` 95d3d759ca698456f61e9d4c57da69bf8b115426fcbdf8b19653cdc4350cc1ba
- `mutants/__pycache__/m7.cpython-314.pyc` d54a9464c05e317ae268d82101944ad4bb7e6d03b2dce1d94c310ced29c9134a
- `mutants/__pycache__/m8.cpython-314.pyc` ac9731c1d152829a1de5f8919539570d3afa61fe7f8673e66bcb85584b50d0fe
- `mutants/__pycache__/m9.cpython-314.pyc` 85e5d854b4d1e759c5acd7a5210c3694be98913fdda923260874191b6d8f3a31
- `mutants/m1.py` 5473fb69ca8788ea46e1c89883d965d5208c0f98f586d62d9df5aea2b5aaf843
- `mutants/m10.py` 345534369231ebc4b07026d27215840591ec0704cfc31d26ec420ebb126ed13c
- `mutants/m11.py` 6784a32f59a19a169d38beea3ec91cd4abd984eb2c261f73adf5c346f461f6cc
- `mutants/m12.py` 71c0ad9d772d68b160ad60670b0f8c9ded4f3d4e9c904544443a1ec84f318d60
- `mutants/m13.py` 6cb9f3927924cfad7046cc4b1a285d4fa592fd36661214a336812e440b4e7c48
- `mutants/m14.py` 15ef4ace62a6030c53af693ce7292ff21422b2a242c32ee7312e0a8ad10ac515
- `mutants/m15.py` 8888136a1048074211a2d1126a9d96648849931afa376462ec6dbb91ee4b49b6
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
