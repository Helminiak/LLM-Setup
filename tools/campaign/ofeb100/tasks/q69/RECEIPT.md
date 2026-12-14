# RECEIPT — q69

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: False
Invariants: ['freeze_gate', 'point_in_time', 'frozen_rank', 'survivor_diagnosis']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `alt_correct.py` fda82d6a3903b47311f3db9ee7a71bf10fd4be62e6585a724637f5dbdeb5c578
- `cases.json` 83d87c0f8c035717211ed57d93238127fad11137c9cbbc58cf47399b4d530260
- `fixtures/both_screens_agree.json` 5a3a51cefc3fd2ee68b82b5898f1f4a658ff01330d11df316598906a974cc641
- `fixtures/empty_eligible.json` 9cc4616542f3beb221fb431591389e4e4f7b7f85195d67d8623a88103721560e
- `fixtures/floor_and_cutoff_tie.json` 3a12ee7d293e4fd2f7376643ea24f02c083dbae33ec6c0cd768373a25f7cb3e9
- `fixtures/floor_inclusive_spare_seats.json` 39c10a3783e66045cf89e6c8e5b88e08efba46ec2dfe98a6d53d4d858d88cfea
- `fixtures/freeze_absent.json` 27de21471a64b6cfae4aa0daa2987402badb61cdb88ab4f656dc73e2b5654a75
- `fixtures/freeze_after_access.json` f239099ade0623a9dd782d656f662aff14e661f50ce84bf35143e5cbffea1c72
- `fixtures/freeze_at_access.json` 01078b5e8835665914bd29861e1a427ec3908be4f2091f82ade9f225818e407e
- `fixtures/freeze_over_gap_and_defect.json` 42190f9a46643e13e5f6a3389ec1c80ec4c307e7abb6408edaed2462afd2d2e5
- `fixtures/historical_leader.json` 599b02e9b6badf2a5845533ab322d3d6e3dd2b5190dc720cda5bd9b6106c9a0d
- `fixtures/inactive_and_below_floor.json` fd9b5f12d0025ca24b21490746b96c174ee8d22c3fd32657ee577c27b6d244f4
- `fixtures/known_defect_over_gap.json` 36ad13b8e46fe2790e70ad0f90f3c141ae01ea34c6e280b907398361ce0f85ce
- `fixtures/late_history.json` 6f9567e618362f5800f91547dc6e40cef972cd7dfcfb842b6358833f10c2bb54
- `fixtures/listing_exact.json` a989e19ed41120a1dda2be9cbb6e15a5e553f0cc46cac987a6f3e7260bb50839
- `fixtures/missing_then_complete.json` 66ca25dd228fd03ef2d665be0dc44bb126523ef11d3e054b4b3611b7a4de06bb
- `fixtures/no_archive.json` 1f03cff34cb335eefbea93d1b16b3a0b9c28b535ff3623dc0be7bebd21444634
- `fixtures/no_survivors.json` 2489ff166a5a4f9b41eea0bbb6f11d734d529da01d902733e3e9f67fd05024d1
- `fixtures/partial_refill.json` 9342bb38c235a141b2e5fad138ecf2ad617063285832cb47812d900b93c29f3b
- `fixtures/survivor_refill.json` 62b9660ea9eec7649927beb9a50f72c0d2be417fbab92fe64975d0b8deba7ed5
- `grader.py` d94430e2d6a4c8e16771153fbe6b943b8706771dc6d3d67b9aece372c8af26e8
- `mutants/m1.py` d6b590c829e3cae79fd9d06cf2c1c0c27d7a3d8893e6084ae2f99f7f888f5e2a
- `mutants/m2.py` ec81dd4555666f97df1f36309b97fc1ccc01788e3b2bf0521c7c785675a0f4af
- `mutants/m3.py` 0ad06d59aeccc4fbea0a3372a8c6a9baeed10aa5c2f994503fb0e476a3bfefe2
- `mutants/m4.py` e417966aa522a2c7f6a23f00f98c824bd503b135af511479c657ff14ebfa100a
- `mutants/m5.py` fa958fcc78ca979725a1d03881a0611e6391516b295802b68ec46c2e53d48f6c
- `mutants/m6.py` 81553a00ab2068f80eed8989705d13eb31c2a4d405d87c8f3779534d5e4157e2
- `mutants/m7.py` 84b7292503502a93d52690f5d9a5a62beb3724f4dc11399e647f2073e0459845
- `mutants/m8.py` 4e248f11da6f92cbb100181c8b21519bc39650471aec456209513491e9d09d2e
- `reference.py` 7c0137e4ddaa4b70d03cb0487c4493a626d399954f3aa5b8c09786a5189084cf
- `spec.md` 522c8d8b48aeabc856edbf2db08ae6d772de7e8afc9512ead282e595dcd5f716
- `task.json` afa1bf32baad167b7206c8e8c1222867410a006f8a12e809c62073f19e01a259
