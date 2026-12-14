# RECEIPT — q63

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: False
Invariants: ['causal_visibility', 'episode_identity', 'signed_lag', 'timing_uncertainty', 'summary_precedence', 'study_audit']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `alt_correct.py` f6383c905002c60df7192821311ab82b4acc6ceee6655e14a352fb8c0f03d0a4
- `cases.json` 9c3b09fcd96f418e8923acf056b352082018d540121d78d4eb10d5126496d3cb
- `fixtures/all_defects.json` 0ebfd639592d4e36ade44a5d99dbb1b2115f69ef60107a26b75eeb0d255bff7c
- `fixtures/boundary_clock_equal.json` c40f9a0134b52db8df1a5528aa1130cb9bf3f4bfad1ea20abf7f5725a7f80a1c
- `fixtures/boundary_future_clock.json` 5c69ae3ee7d49ac5148dced536131efd742fd5ba33a3f5377143b03c8fa33631
- `fixtures/boundary_late.json` 026718591a81136c749b28cc5827d773105df2ae0adf6fe4d38757bacad0be3f
- `fixtures/boundary_receipt.json` 6a8f7fe90aa1592dac282d0e6ad0561c5ca62f1835e1ae736235e8fd92170ead
- `fixtures/boundary_session_reuse.json` 7c9dbf2f61b2e1b114f7075b8425ed562f7c490f18dedbfaec71ecb4ac19bc9d
- `fixtures/boundary_split.json` c6479d6a9f4d31e389436d94d54ead1c9413259df369b3c853fe2ba48cf083a7
- `fixtures/boundary_touch_es.json` 2ad16fb6a06500ed8fe883e9f7f98a9cb268cf68ec7628043b54527e4ddc3ba2
- `fixtures/boundary_touch_nq.json` 5654b7afde4473d3f70aa6c53b2e50563428c83a269dd5567709502c70069639
- `fixtures/clock_inside.json` 5a4de5f6762782a0810c6412e5ff87e24d383db35ce42c805e3c6e7ee9dd42f2
- `fixtures/empty.json` 42f940f38f909f69a608347f0dc0cd7b0bdd1d499979a187cdfc11bea977f8fd
- `fixtures/es_reversed_receipt.json` efba1ac97528bc821e3409e7c76850f71f6ad8dbe3aee42db9e65ec5daaada18
- `fixtures/exact_tie.json` 7c805c3a4d0232fca0226b12c949e690b14048f6d38e7a41ba60fa6dd0c41fca
- `fixtures/inside_overlap.json` 7fdc3f9738e33b15863eaa95f632a787533420dad27897459248710a87247256
- `fixtures/missing_over_uncertain.json` 1d67eef46545aa26c326ac4cf9ecd0b16a8a58ff7fab6cff01655817f28fb5b7
- `fixtures/nq_both_stops.json` 56daf0f41f171ded940096234b2426d795691f343000effbddce60679f874cd7
- `fixtures/order_session_before_episode.json` 0e804bff07bed138875cc7c6e956e9fa63296cc1476da4195fc39a846f6d9188
- `fixtures/simultaneous_with_es.json` 79413559c1c7eb95cd8dd1e302cec0b1a40fb864bd3d7a9d68b73d0bbac0f369
- `fixtures/two_agree.json` 358578f233ffa5ed5fb8cbb9af5addee89793bff66987d5adcf881165c5f9c87
- `fixtures/uncertain_over_mixed.json` e6e30cac1d73cb45ccf4e9a34f9d9153ccdad46399844a1c7e92ae15bf15ec5d
- `grader.py` 9351d56589a6c87edd218bafa31b14f4ee55a3b399fd31f15eb444d2ce22ab03
- `mutants/m1.py` 0cba211a7729b296c15a665f6914dc1e2c1926cd96cdf08b7947d3f385424595
- `mutants/m10.py` 564e0440fc9231382dd62553dd2c5516e5e8d3a6fcc6b9fb980ef85fdaf8f816
- `mutants/m2.py` 75c1761baa7181431f5dffd6a7d81ce00a11f0a7974377d2e95340db49e2ae20
- `mutants/m3.py` e0b02bb13c9912b1d5e40e40163271fa905635557dd40309e3b2102ed3e70674
- `mutants/m4.py` 53fdbdfd1596fd6f84b01cc00c7c7b6e1bd14fc8745b92c0978bf4b6005c36e6
- `mutants/m5.py` 12e56457d23137383651e338351d3f6c43a638f7934f261522b54079863d7c25
- `mutants/m6.py` 0cc5100aaa56cd56601a8b9f5399f2724eaa0cd1fed495e9554fabfe7c5a2a55
- `mutants/m7.py` 32dc741d6ff77a9c589bf6777ad88447518dc397708bb4597fc478caf1f8b10e
- `mutants/m8.py` 275e6ef87a58a8c8db1673278f3ae3b1f07d360d0e2a4d4b4c4bbfbceebdeb1c
- `mutants/m9.py` bac129a89018034ff76e2957769082d432ef45a7f29c4a37d8349f6683e8bd21
- `reference.py` b3a8d30cf829ec8412612694cfc9161f856cb39fea55a20765a6c27b60b5e165
- `spec.md` 8e1c5ca429c7238b5d74f67b218c0ff70fe30349680480dda56bbfecc99fd995
- `task.json` 99264dd58f8c7208ca762dd416b7d1f545e3372e07ef696971556d435a9a5343
