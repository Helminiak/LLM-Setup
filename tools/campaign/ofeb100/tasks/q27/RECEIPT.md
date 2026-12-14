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
- `__pycache__/grader.cpython-314.pyc` 9582af3aa7d204fe2cb8e1e3a16c5b8150572ece5f3af76885795e5af861e4c7
- `__pycache__/reference.cpython-314.pyc` b3e92032dd93bbeea90552d1f662d23f037c699d709b88019e96393bf81c4159
- `alt_correct.py` 74dce1cd6779a74da8d066badee69389a4cf67d56c9d2c2033760f5c550e4185
- `cases.json` e17c3c08b38afe1df233ae9fcd65e6a6b5a0584582e71118c17cbd8e5e74805c
- `fixtures/duplicate_and_cancel.json` 5e6fb3308c3401bf667dd91a69af33169325612d673a78930a8b4c96cce0daab
- `fixtures/fractional_then_add.json` 8fd799d50d08695225e09ad15fcbd2616f94a29a9d5b7ee9d87522352203e0b5
- `fixtures/partial_then_cancel.json` 2d1480c1e757205f47e3d35b2e50f683a7d4a02e61cb3d014753555eb94a02d0
- `fixtures/race_boundary_short.json` 06d064d80fc9fcd0e5126f6e222d9072cd59d1923f749906031d5824da33041a
- `fixtures/race_long.json` 0cb01b2302540b29d8ab1d0ac4c6d2d386047c97a5d336273ea6742a0b87640d
- `fixtures/realized_nonintegral.json` eb4d8562cdd0cfbbcf0eb9e4c1088b1edaefe147f837be901854939efd91bfca
- `grader.py` 1f61df6d14d3d5b65a4dcf3e3723ec18ad9aff5883d2b75e1579297151fe348f
- `mutants/m1.py` 274d928e9cc6e324c3f98519f5a809c24d10b6d55a1860c79e4aa6583640681b
- `mutants/m2.py` c077f2c2c5def300c78e2a7d02e6864edd94e91272c883ea3480d3df713dadac
- `mutants/m3.py` 538dc97b31f80a8b499dae1f4171764340b0fd6be9356c88964302166e8b0ec3
- `reference.py` a5b7d9bdd5fd8f02eb196ce47f7309d13d1e1ebf70eacd2b620617cd376f0a8c
- `spec.md` d22884c8e51e51de04fbfe2f2d3009f3f49d9dde8e7755bba8dcb2d5fadbfdbd
- `task.json` 6fd58e9a04d00ccd2a0d92a2e89c7477378db52f646605f1ffc63f61936125c1
- `test_oracle_rejection.py` bc33838c51ea8553d594f0625ea8e0192dafad868f7bdec201b1aa2f0d97545b
