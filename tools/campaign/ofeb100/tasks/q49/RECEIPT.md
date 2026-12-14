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
- `__pycache__/reference.cpython-314.pyc` 0dd2ba5647612dd76b24511ad05fb0ce970eafc2a5324b7b130b55fd7f7faa86
- `alt_correct.py` 109f27368c4961a5a21a9932ba8c71aff52bc635a7801b608bf49e7b5d664259
- `cases.json` 345d492b6e2c09a10bd1be2be3f65ce1324445e63a47ce6efa8a5800e5eb0fe2
- `fixtures/auction_requests.json` 4720a0f7ef0c489aaa8e0e2e677c278581317ee3fe360ccc051d84fcc4799a96
- `fixtures/scenarios.json` 4720a0f7ef0c489aaa8e0e2e677c278581317ee3fe360ccc051d84fcc4799a96
- `grader.py` 09e6d5ee21176f2341f2c49585f6fb6d045ff451acf3fe35b43e7e622fd9e8e5
- `mutants/m1_lookahead.py` b1f874bc3ae84d45585da666f6709948e82b89443dfefc87ac61c5d42c4f7035
- `mutants/m2_phase_bleed.py` 6ba0d87af41da53b486a38d76b9125977c65188bf7cea51fff3453ccedacb9bd
- `mutants/m3_session_bleed.py` b09d9fdfb06fe36fbb0fffc4263f269686e6e69ff1df74bd5e6e94528d14b3da
- `mutants/m4_incomplete_fallback.py` 5505ffed12204d8e0498d7c7e389a5fd9dfb5abd8e52ef0ba46bfab5e62b3b32
- `mutants/m5_reference_first.py` 8ecc036e5a4ba37342893fde4972f64aac70a62fb6898f684421b3c34a39d945
- `reference.py` bad4316d22ccbc70bca6dab4e7be051c49d5efcdf2d370b569ebaf6061e5452a
- `spec.md` fdc38afef29b4a6185a9d5ce395eacd037ba72ff65fee57eccabc715b355b5af
- `task.json` 0d92f248014227273ad904e4640d9afcdfd97bb0e7f79f4d53f944ff5a604e13
