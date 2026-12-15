# RECEIPT — q30

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: True
Invariants: ['no_unauthorized_size_increase', 'failsafe_on_stale_or_unknown', 'emergency_inhibition']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `CITATIONS.json` c4fd827d86950a98aed6fc93a2d76e681b198d49861768265a1217d1c7345a98
- `PROBES.json` 8981a6ee4b727395e522fe5c9f85539ad054064eb50edfaa19571682fe0869c5
- `__pycache__/alt_correct.cpython-314.pyc` dd27be8b4e473c94c0e3a6b78db659053e33447ee38d8588121d17cf147f5741
- `__pycache__/reference.cpython-314.pyc` 973fbfa55964e59933b08d042d740a69406968c113900bd8afd19c83dc03bf53
- `alt_correct.py` 541be39315d99e9fc6729f7f088d3fe666896cdc335ed9654ae4c51db5a13d37
- `cases.json` 8af2776b58a7d8622fa895948808b3afe7cf8e7b4f37db638abcb894083eae7e
- `fixtures/scenarios.json` 75afab151d16e3126ebf42ac26e75ce3020c288f35ebefc8d10e8756ad58aa0a
- `grader.py` a5b1747f04443e7aa5f7bd2f575aeabd45e0035a9ad744b2b517b86a8603589b
- `mutants/__pycache__/m1.cpython-314.pyc` 32cf5406e85da0840ffe62743cffe93d3da3433b2a55f6110ff0ee237993782a
- `mutants/__pycache__/m2.cpython-314.pyc` 3ce9d557a92bb6cf1e2fbfbd8832b591cb0585cd450d80326bd1579bdc9e215a
- `mutants/__pycache__/m3.cpython-314.pyc` 5115a3bdcd045afae37728dd4e4a1b63ebc770e7c2c889af0b162e525506561f
- `mutants/__pycache__/m_crosszero.cpython-314.pyc` 2bf914e6139d038a0fbc0273c37beabdaebf65d580d7fb043e3979d9e8452164
- `mutants/__pycache__/m_dup_shadow.cpython-314.pyc` 596c37e370a4fff2daa9294f5143d30504b3c6506c228e993089d07a89dbb219
- `mutants/__pycache__/m_empty_fills.cpython-314.pyc` 7cd1f013a1465adfee7ec7bac20e329e834e38d7d6c6916653d6b6ff97cb513e
- `mutants/__pycache__/m_flat_stop.cpython-314.pyc` 58fa9de6035cb3aa6eacca245f4fb557fdd8bf080ba62864fb750afadc9fb9ef
- `mutants/__pycache__/m_future_market.cpython-314.pyc` 1e5f1791316bd5a5bf99a788fdbbba069c4f4161e807eda4419dc02955394b61
- `mutants/__pycache__/m_hidden_cancel.cpython-314.pyc` 681ad1d0071902f8c4b4f1b7e07a6b1d92ff1c1b8b0d749917aa88b6e6ba163f
- `mutants/__pycache__/m_leaves0.cpython-314.pyc` a9e312de1e49b043e96a58c1c97a2a313868f558e193f8ace3f8b9d7d56734b8
- `mutants/__pycache__/m_market_first.cpython-314.pyc` 7a16c5ad96381c567b3e80e5686d647f4c3188a275784fd8ac0bd932f53cc1dd
- `mutants/__pycache__/m_noclamp.cpython-314.pyc` 7e8f023784411229e7813239b16f238e0211d37f6e9dd2ee0abc12337e84d190
- `mutants/__pycache__/m_nonflat_nostop.cpython-314.pyc` 0219358152519affa384d47eb98073e728f286b97a111e88d9ff47fcc7303816
- `mutants/__pycache__/m_release_any.cpython-314.pyc` 07f4b80e2ee752c5149c62c3e5b63d84ca25a19b54a170fb917dbe2558fdd173
- `mutants/__pycache__/m_unreduced.cpython-314.pyc` a218a213ba523d628b19c87fb1d671ec9dd7c90f12f5ccd0353049bf3e6d36e7
- `mutants/m1.py` 4ebf0f16274ac36e434b993f1fa79a8348afd3cc2b558e7a12061ce44ca5e8fd
- `mutants/m10_leaves0.py` 0dacc60402baab451336347eeb6643d41206a93f99f80a2999f27ab4fdecccf4
- `mutants/m11_market_first.py` 248922ff66645de2643492d6f14b30031c41a6cfd94c58e41c33a8c55ce66784
- `mutants/m12_noclamp.py` af5c2ba6b8006fdffb21d2bf8c63cae64facb2903c8c33cb154e5048976eed78
- `mutants/m13_nonflat_nostop.py` 20e8323ebee8879ecb47ff0c7f5c1610962e31932ce19002ca6818a7f23ddc81
- `mutants/m14_release_any.py` 61449502a7164a6c937a402c48f6f91ce70ac013676b2d6e20d79fb360664c66
- `mutants/m15_unreduced.py` f420e6bb2edc90ff807bf4f6eec48357069bb7bbb42bc5b47f3f90035ddb8896
- `mutants/m2.py` e2b78070d5f7dce12477a9d7fe88eae4fa060260bd7f022ddf09109532bb3fb2
- `mutants/m3.py` d547afa1a2c82adb1f5e840e174948da5b0c020055a61c440504e50865c7874b
- `mutants/m4_crosszero.py` 65a086a14a26d97e75b06196327a46734e8c285bbc65c4bdf7fdab471a2ab88a
- `mutants/m5_dup_shadow.py` 4dbc71fa8a4a690bef03105d964f4d7ab65cf5266203de1b915833aec1ef1519
- `mutants/m6_empty_fills.py` 91281e9b225739c0dcda5a6a34e214879ef4b8959031c78ceae2a367f8605f72
- `mutants/m7_flat_stop.py` 76c3595a7f430e65775e49d20e402e1e7b271f4401262c01fe2f7a4fd69892c0
- `mutants/m8_future_market.py` c72d3f0d2ae5c30f235fa7e11b151f590604ab80ea3d5a62a5b52f70036eeeee
- `mutants/m9_hidden_cancel.py` 02fed75411ec3547a3d15157f30627cc042e27ba29f6bb9f55f83f80ba6214a4
- `reference.py` 1ea8f5b7b207e754d0ba18275d242b48e68bd28d618ac5571567728f39ce64e1
- `spec.md` 78430875bda4948628e9685b4cb2f77f8809668f9189f099fe7f5f3ad47f7817
- `task.json` 93f868e1b6b1b51fb2ca61f054c6e00685477d6724b60e0fb902239eaa0ddbcf
