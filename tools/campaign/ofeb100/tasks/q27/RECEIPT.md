# RECEIPT — q27

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: True
Invariants: ['no_duplicate_execution', 'partial_fill_correctness', 'position_reconciliation']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `CITATIONS.json` a5a8a8a0b2e61af22125737c8f470260b192d30e9d1104d1245a2c959d119027
- `PROBES.json` c7854ecf8fe2f8664dd3a560e4a3ae6e81352325dccf1bfd81762684c3772bf6
- `__pycache__/grader.cpython-314.pyc` 9582af3aa7d204fe2cb8e1e3a16c5b8150572ece5f3af76885795e5af861e4c7
- `__pycache__/reference.cpython-314.pyc` b3e92032dd93bbeea90552d1f662d23f037c699d709b88019e96393bf81c4159
- `alt_correct.py` 74dce1cd6779a74da8d066badee69389a4cf67d56c9d2c2033760f5c550e4185
- `cases.json` 06ccd2824d99ee355ee4183ded63b96e1308e4a0ef3c064dbcee5d112063efaf
- `fixtures/active_cancel_at_filled_target.json` 714f0c68fffb46895eef11e69aa4d80fb4dd7b28ffdf57acd36d5824b7cc020c
- `fixtures/duplicate_and_cancel.json` 5e6fb3308c3401bf667dd91a69af33169325612d673a78930a8b4c96cce0daab
- `fixtures/fractional_then_add.json` 8fd799d50d08695225e09ad15fcbd2616f94a29a9d5b7ee9d87522352203e0b5
- `fixtures/old_cancel_keeps_working.json` 9c67e8f67ff91fb917c5d0be1e8d58ff89f358eeb017fda28dc7b18089b4a6e1
- `fixtures/partial_then_cancel.json` 2d1480c1e757205f47e3d35b2e50f683a7d4a02e61cb3d014753555eb94a02d0
- `fixtures/race_boundary_short.json` e07ad2b4ba0338112a68cfaf554f0269b978e47f48527fe240785ed6891e00c0
- `fixtures/race_long.json` 0cb01b2302540b29d8ab1d0ac4c6d2d386047c97a5d336273ea6742a0b87640d
- `fixtures/realized_nonintegral.json` ffe188c70d41092d64fe2ac904da73fc82be1e217bea238451ab804a9d3b6235
- `grader.py` 1f61df6d14d3d5b65a4dcf3e3723ec18ad9aff5883d2b75e1579297151fe348f
- `mutants/m1.py` 274d928e9cc6e324c3f98519f5a809c24d10b6d55a1860c79e4aa6583640681b
- `mutants/m2.py` c077f2c2c5def300c78e2a7d02e6864edd94e91272c883ea3480d3df713dadac
- `mutants/m3.py` 538dc97b31f80a8b499dae1f4171764340b0fd6be9356c88964302166e8b0ec3
- `mutants/m4_old_cancel_cancels_chain.py` be8aac1727cf726c70c94ce233990c57c8848caad543b2144627e522e875b63b
- `mutants/m5_cancel_beats_filled.py` a1defe711cc97af1f395c275b5836e5f9f4abe46bfeb3bfa0f615114455f89e0
- `mutants/m6_task_json_precedence.py` d4e3790367c0cadd3dc8f87d915fd14b418cae5b4e28c6bc3cc707ff5e364147
- `mutants/m7_duplicate_after_replace_counted.py` eb8a87c08ac227906bbbd2c5321a7994cc69ee69f11fbe5a8ee57a74ef51298b
- `mutants/m8_truncate_avg_on_close.py` ec8e465107342376df625dc6e1d7efcb03fc4b0279a07bab7a230fde077cfe07
- `reference.py` a5b7d9bdd5fd8f02eb196ce47f7309d13d1e1ebf70eacd2b620617cd376f0a8c
- `spec.md` e20b41e8b85f057a8eb377c4df71985ad4ab87bdbfe0a1273893aaaac4eb93bf
- `task.json` 5765264289415726b310c58597e4377336a99d3f0928aa7e1895e45d27f8519d
- `test_oracle_rejection.py` bc33838c51ea8553d594f0625ea8e0192dafad868f7bdec201b1aa2f0d97545b
