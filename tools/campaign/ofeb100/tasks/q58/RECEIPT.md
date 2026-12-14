# RECEIPT — q58

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: False
Invariants: ['exact_rational_threshold', 'family_denominator', 'bh_step_up', 'correction_binds', 'sample_floor_lane', 'integer_cents_economics', 'deterministic_ranking', 'validation_precedence']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `alt_correct.py` 8647822939c6f4a22bc926963b7c29429a3e4ea1c142ecf7c9cbd67bd5a12fcd
- `cases.json` 96ff313faae831d55498e800bc579a2b02b20b57cbee12eba7082f8a4306bcfe
- `fixtures/boundary_float_rounding_trap.json` c4b65286718480de61830f83149dc8548d129d866e9a1951ce978e04edddf3af
- `fixtures/boundary_output_order_shuffled.json` 68b4f629614fc1f43b7eab63dafd2359755d587b444d93517893727203905da0
- `fixtures/boundary_q_equals_one.json` a3c9ad8f0edc2ac5812550d807914b626bc9660dad4b0cc426fdfeed1f983690
- `fixtures/boundary_sample_floor_exact.json` fb3c8536d507f2a19caee506635189b1419f0125c61a8e552e7efca75ea93723
- `fixtures/boundary_step_up_crossing.json` 6bc977c90678438bae5f73173c6f4dece5cfb754dc6c1f5ccb9c6974a2f17ed5
- `fixtures/boundary_threshold_equality_inclusive.json` 0d9800e18063a51bb48ab645673ae7f31e4a6bd4f54ae13ab6f3f1511b13c913
- `fixtures/boundary_threshold_one_unit_outside.json` 408204f51f671ad08fc27ec0d0b42b578b0f8951a707b8e043e85954f4d2bc66
- `fixtures/causality_shuffled_family_order.json` a27fc4a4ca771a6dce185904a84fdcf4da949be9667efb692cc80a66c3e7ac7c
- `fixtures/interaction_invalid_over_unknown_leg.json` d2579c5ac63289d112a0bc01e0934287358ade2cedb654a57b4341e9ea592c64
- `fixtures/negative_no_discoveries_clean.json` c9fcb48319aee32a59e0f0b4ef17c7b6763521af77a2b32a489a65196a67d5f9
- `fixtures/negative_uncorrected_raw_significant.json` de8d8cce4ac6a7c147e3ec0a1fbb4650af4d7b147276aeb38f1bc88f6ca4e3a2
- `fixtures/negative_unknown_leg.json` 482f9edee9bef5d71d5e988ff62704c9b001a632176169d5b183be6628611df1
- `fixtures/positive_bh_discoveries.json` 0a5ae8b4bcce8dfc99e80debe4a2ad5f8dc6b71be68d38d097288f9b09e4e53a
- `fixtures/positive_mixed_legs_and_thin.json` 9caada363630619e1fcc467abcf0a6753c4d78deb7cd2e3fc6b3a68fbc54a95c
- `grader.py` 87f4acf02b8dbfbaf23903066cdb35b46dfa228a5ebaa7a56b2434725c028975
- `mutants/m1.py` 9194a8ca8252c8859f0175ca4ca2286a1eded4de7157f58b8b5193795f6c2b60
- `mutants/m10.py` 17d3cc1720f334115429f50646722b940973b98976e5dabf50d8faeb8f0ca9d6
- `mutants/m11.py` f10846d2c8cffa39ecf7ab3cd1888e3220530cc8678007da0583f6f0729d3820
- `mutants/m2.py` 8990a1b7d277346065bb3ee29d53dd6bd4bd81e55319e9851f7d918298307e95
- `mutants/m3.py` 2fb8a4e23c5146b33c4f6999c0bd3d2b69bddb156d81f78d7e0dae9af3769e7e
- `mutants/m4.py` 3db5eeaeb4b0ba6445c69e0a717775feb0856003aafbc22ecb37f00a82c3eaaf
- `mutants/m5.py` 27fa5f7ba054c2999e5acb6ff332725354dfef1f66ff8cf8ab620da509c30306
- `mutants/m6.py` d542e4d2772b39f53aaf47582a76e0ab85a18348742d456847474e79f0568575
- `mutants/m7.py` 2f6c7a34a636cdd91e30d478f9d2465514951ba5ff124ab2d25ad6f5eb35418d
- `mutants/m8.py` a6a63562f652c716797719f8671834dd0824ab46f2aaff6d2b59348db1985732
- `mutants/m9.py` d978b6cc79c11c3e6eccef5f3658dc001275c040d53ed55872ab7d6183776285
- `reference.py` fec5f22803dec4239a27c1adadbed0b2d7d3e8618183915cd277845b68759397
- `spec.md` 14b7676390de34f0d21ee8c12c25b5ffc2ba33c15be39b12b18dc82f38fb57ee
- `task.json` 715792a76f78678cfc04b5c0615429e2b238fad4978321dd2c42c581d9b2d990
