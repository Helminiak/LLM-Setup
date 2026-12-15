# RECEIPT — q49

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: False
Invariants: ['as_of_visibility', 'auction_isolation', 'abstain_on_insufficient_book', 'deterministic_clearing']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `CITATIONS.json` 21912cd92bfe163ca122f09159962c332ee85119e8014587c9da56353063e174
- `PROBES.json` 49c96b2db9c33586ba90ae5619e0fbc24d62b233b4cacd8037d4c3c58adca5fd
- `__pycache__/reference.cpython-314.pyc` 0dd2ba5647612dd76b24511ad05fb0ce970eafc2a5324b7b130b55fd7f7faa86
- `alt_correct.py` 109f27368c4961a5a21a9932ba8c71aff52bc635a7801b608bf49e7b5d664259
- `cases.json` a9d6e15ce05a2d67ddd7c9d77dcc03ec0124dfce01e4d65bb40fa0e350088bc1
- `fixtures/auction_requests.json` e8310aec4631199cc4bbdba4d042b4c9f9c580287cbae0c6bb1a318e5c80e7df
- `fixtures/scenarios.json` e8310aec4631199cc4bbdba4d042b4c9f9c580287cbae0c6bb1a318e5c80e7df
- `grader.py` 09e6d5ee21176f2341f2c49585f6fb6d045ff451acf3fe35b43e7e622fd9e8e5
- `mutants/m1_lookahead.py` b1f874bc3ae84d45585da666f6709948e82b89443dfefc87ac61c5d42c4f7035
- `mutants/m2_phase_bleed.py` 6ba0d87af41da53b486a38d76b9125977c65188bf7cea51fff3453ccedacb9bd
- `mutants/m3_session_bleed.py` b09d9fdfb06fe36fbb0fffc4263f269686e6e69ff1df74bd5e6e94528d14b3da
- `mutants/m4_incomplete_fallback.py` 5505ffed12204d8e0498d7c7e389a5fd9dfb5abd8e52ef0ba46bfab5e62b3b32
- `mutants/m5_reference_first.py` 8ecc036e5a4ba37342893fde4972f64aac70a62fb6898f684421b3c34a39d945
- `mutants/m6_ignores_revision.py` 52f5848b8d115e44cf74194b64641123ebfd172da328cd65c3162641787ea0fc
- `mutants/m7_age_from_receipt.py` f66c41cff6e6fa436aeaaf7a0b1a5109777fb28de5eaa13b25c55c4593fde6a3
- `mutants/m8_any_incomplete.py` 8dbf53d458113952916a732c2bae552b7c019f4d47c856f737472f9a9528bb85
- `mutants/m9_stale_before_closed.py` be8af14b5074b65456a3bb1bf026d2287082b8a9380d65da8d3196decd9905ef
- `reference.py` bad4316d22ccbc70bca6dab4e7be051c49d5efcdf2d370b569ebaf6061e5452a
- `spec.md` 06c65694436566e6a9444162546013c559b81d9dd62e7b7d3c1a0a8c522d7885
- `task.json` 6b797f6ac77a8fd2415467ae540e36beeef0db36ffde787a02353d1f5cbf5a20
