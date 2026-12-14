# RECEIPT — q57

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: False
Invariants: ['freeze_and_causality', 'complete_ledger', 'matched_excess', 'deletion_minimum', 'stop_screen']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `alt_correct.py` 3a1f0a1e4cb9f27dc4e9595d34dffadfad83d2686d49688cc7f4d3d83f6a27c5
- `cases.json` 509e944a8f5f62fa8449749025685eb88aa323d1f563fff2efdb8e28ed3149c0
- `fixtures/breadth_6.json` 02bf3e6731a402951a6a0dcc89e26e2a5425e105b0964202e6c0634ce6d1f64d
- `fixtures/breadth_7.json` aca05e7532a3bf512c2a10af56d2d0275d80b205925563c1a24500e23290060d
- `fixtures/breadth_8.json` d9b807fb1bd26f9a61b191aebba34db4221435cefae5d0adc46c4b11db396ea6
- `fixtures/deletion_0.json` e4bdd89510e6ce43ec9d16c5d80ea45e82b97ff710b262ce8e63596a9270f811
- `fixtures/deletion_1.json` 61c108ea15b7534b394f6772630badbdd94d305dfa0b470213b976d387249534
- `fixtures/deletion_2.json` 1d2c741997d5ebaa066bb91470a052933798b675efc561f72406596d33340e28
- `fixtures/empty.json` 03d7f60ae3f536386957371c9b7b57e2d118c9d364930ecd2f3b56fc51c2f0bb
- `fixtures/empty_vote.json` d52b0643f6414b35000bd0eb9a640665521298e0195bce34a73c7e08c5828fdd
- `fixtures/event_bootstrap_before_missing.json` ffb908b721b056630781bdf1531abeed5857797e5ef2ed0ffe4f84500e44265f
- `fixtures/events_29.json` dc9a018ff303022068044a424fe63c16fc28066e552c1c0e3caa45b44182e093
- `fixtures/exact_floors_and_tied_means.json` 30886ab17198f618028289c78929587d355e2df4016bbc9423e962363b57517f
- `fixtures/freeze_equal.json` 587960676162f29037ec92c90a0df15070c46d558838d1c002ca104b938bb991
- `fixtures/freeze_late_before_method.json` b8adec90f8809558a75b51b8c13a73bf5027fd7285ab30f164d2bf6d7b2442c9
- `fixtures/gross_winners_match_baseline.json` 1c0e15eb327961fe63e055cd5eef56fed58ef179e69e500dc082ffa04476e1a8
- `fixtures/late_before_method.json` 53d031acc75676678d060356792ba48a5c8c59ccb9d42ef66079985cc04fe966
- `fixtures/late_uncited.json` eacb249058a97b4de84d5ae888a9e715297c88a42e2c030c82b580804d2f0c37
- `fixtures/missing_before_thin.json` 0df36ba1dd545b50874519cd4b9ef88b17fb62249a610c4cdd34a4617ebca121
- `fixtures/missing_uncited.json` bb0fe016f5a237afaa6a5475e8189f7ad76fbd4a123296b211e025073be2af27
- `fixtures/no_bh.json` 22fde5efb99b7a7ded4b5f1a58d6f199790b042914e95c9a67ca31d231cd09ca
- `fixtures/omitted_loss_stop12.json` 49d4b4a2244b86589a0e03dd5c2b15e75ef4a414dda87b3ffc217545dca33621
- `fixtures/sessions_5.json` 4e9c0e0dfca959d30d4050f132365314bd36b91f55d07ca6f7c0adfcf14e4366
- `fixtures/small_sessions.json` 7669ccfffc6c7c2c90ffed0647369d6026896739a9969c26e89783826afedfb9
- `fixtures/unequal_blocks.json` 8b3198a0e45bc0a56600e18639a8f2968b98cbb50c166f62a2a881b356e417f7
- `fixtures/wrong_side_only.json` 9ba20ebcfa3b220a5ca9ff02e4a4936b0f3596f499aac5c7f00609bead84d6c0
- `grader.py` 1f82d7b204587333a99d96604d720684b887c513d375d8b53b3ebbbf98ac0390
- `mutants/m1.py` 1568024d61e658b53c8c893cc49fa9f724b04b803fd0025fba6d9e699db0e4f5
- `mutants/m10.py` 87873c2ee4b9577963e85d410ed4d349e58e35222e091437249ca9edb31a2727
- `mutants/m2.py` bf4be4aa4197a67875cd101d7082fce54d821a598c2178d6720e505ffd135dfd
- `mutants/m3.py` 4fac07bfdec4d812859b161101aadc0c7467c2b7c5f7caa61b99f07da05f4fe3
- `mutants/m4.py` 57d93b4fab8f791567aa704d1845ade318fe9b54acd654732776c258add89ec4
- `mutants/m5.py` fee2cd6802ba9fae4ac1a48fc655d027a1fbe84854e75f42a0c4f9707c0dbb3e
- `mutants/m6.py` f89f1db72a81279e7a2c347c83ace40453d7396fd805e3ba948dfec64130a316
- `mutants/m7.py` 15d2acceea4e0c6a2b77a8b99ae56bf230e31deb87fb50e3b3fd84ee4ed3ce18
- `mutants/m8.py` f3e55535d69823c94620c1eeffdfd4b923382bf56120602dbb8576600ff70482
- `mutants/m9.py` 172750c9b5a0767e3293dba3e5feb56a5e042d0a60375b3b434b845e3e858c02
- `reference.py` 8f379818c8f2709343228beae84888b7cde3d72d8988295a3c45b3f0a6ce6f73
- `spec.md` ed2cdd1bae56996d0ab01de6a1d1ac34f8696dbec9faf67885733dae99839896
- `task.json` cbed971411aaa0a1797a0e66f28fc2dc9f21f9dfea1ddabf7a9d08f13b8033e3
