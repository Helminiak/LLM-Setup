# RECEIPT — q43

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: True
Invariants: ['no_duplicate_execution', 'partial_fill_correctness', 'failsafe_on_stale_or_unknown']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `alt_correct.py` 5cff7ea011a9d719d7c8d925d3530986b3db66d049dd91dc029d7a42b837b389
- `cases.json` 95e15d6518dd37c207af465155801a980210c98243ad61d6460be1e6f01a4e6b
- `fixtures/buy_partials_adverse_with_positive_net.json` 3343c06ce8156c2fbec84a9445422bf0a681d3275079b5cb62cc81df6423f854
- `fixtures/calendar_short_signed_favorable.json` a9cc361724d3f63bf78f1daf7da410a251993032e2202f0d1867f764ddf5c12b
- `fixtures/causal_quote_tie_and_foreign_session.json` 328bb59d644d9d58426fbe1a315152c00b4869f843cb773e019c9691e187ebd7
- `fixtures/crossed_latest_and_horizon_pending.json` f0bebb34822d80034eb7464de7817a5411e546636e73e7a6a54b32807c71c488
- `fixtures/empty.json` ecc951a231e0e4770e110b4f9dc192d245c074802fde3ac7f7193af7fc722edc
- `fixtures/large_ticks_exact_cents_flat.json` a3873bbded3b633c99a3f35dc7bad142a12461486b079b5959af3ab286397e17
- `fixtures/late_replay_missing_horizon.json` 8c0fcc68f495eb47774ddb53971f99f666a29ed3fc62e17fe9dfb538de52b90f
- `fixtures/quantity_boundary_and_replay.json` 015f441623731cf9c74b4ab774accce1d7bf27b62974c8b917913c7f4dca34e1
- `fixtures/quote_age_boundary_ns.json` 94ae362503e01255e43e8261290c4ff933c58ebd913f250ef9c5ea5a3af50755
- `fixtures/replay_and_cutoff_boundary_ns.json` 67e277e6a06fcdfa3d57be28b15cf8f2da5b934cf7a31ec54fdba7a240d8eb76
- `grader.py` e82ee5068ba62e7757551a3a3dfbe5836f8422cbec6b04b79c3912ca881801c8
- `mutants/m1.py` 22ccd2e3648caedf06102cbcfa13ac6afe0f930bb37de05bb71795b9cf3601dc
- `mutants/m2.py` 9e15e20e41cd3436330f769602a0cbd9d158df23658b710a78c9e2fef1a8a33f
- `mutants/m3.py` c1f3178bcbb5a08b24d7dcf116e91cf14d5e1687c184b86b5e11c8b3fa9b916c
- `reference.py` 4c118aea6348c69366ca3cbac879ca36ecc2e3da9404638ebc66ed788b230500
- `spec.md` f354548a3efcfb40615ed7d8da153fc4b7ce31050d414121aa75287cf5874cfe
- `task.json` 13fc6567ad3d5390fe6ebbca4e109acd614404560574452365485f88c13be759
