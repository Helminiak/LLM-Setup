# RECEIPT — q55

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: False
Invariants: ['no_duplicate_execution', 'position_reconciliation', 'failsafe_on_stale_or_unknown']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `CITATIONS.json` 6a20ec0b16af792233eec258052116e159a6e7dcd3fb34fbc1a212a7d7f8f20b
- `PROBES.json` 73b41d3b9d80a8a99549f353a81578af5e5a563a7eae936daa094c62fe5365b7
- `alt_correct.py` 489820ee89cc26fe2951fc7f33e0775174f897245a82a2773d2ebceb73578f4c
- `cases.json` 07c8509d2de41bfc43aeb8b044b3729041bf659e83f1fd7369ad6285a18bf59d
- `fixtures/scenarios.json` 43603c670d130a1dd8492d805553e048a016150c6fc6d950b9897854f17d5f34
- `fixtures/vectors.json` 43603c670d130a1dd8492d805553e048a016150c6fc6d950b9897854f17d5f34
- `grader.py` 6f34d319abfce0efa0cc7aab459880137aaa753ec5ce89e6ef42d25b359f034a
- `mutants/m1_no_dedup.py` 29422b856f16a2b1d7c94c435c0a750795c675b57afb67f76a2b30db2d801380
- `mutants/m2_first_revision.py` 983cd863ab7faf86ebe4bbe5848bc9bbcbc823412e001c49ff2e0b5161ca2bc2
- `mutants/m3_conflict_first.py` 98b3cb69d33342e7f6f79de4d14334687d36fd2477176e24598512d23f45b31e
- `mutants/m4_no_fill_sort.py` 68e98d853a99f7e68b1b28813b5141785ed877c08bdc13f741279c59728b846e
- `mutants/m5_conflict_side_only.py` a6578588501541aed1eaba84eb580fb068b86d132102a29f6545e7ccfb585bff
- `mutants/m6_sort_by_event_id_only.py` e8a7153a19baec82fb7c6c3e7efdacc7d0fb3fd43199e7c3d2352ce71bcae8f4
- `mutants/m7_recv_time_overwrites_correction.py` 28ce8b2e9e69b22e82dae3fd616d00d24cb7dd0dec929f44ac0ce2fa948cc5c4
- `mutants/m8_authority_before_revision.py` 75026aa24fe369fba1e4281ec7a72904327573044508e71995b902f25150bd7c
- `mutants/m9_partial_ledger_on_conflict.py` a576f38b325691fc0ecb01dbda3a005a0cec91208931d6403c8526dc0cb17a01
- `reference.py` 93715fb371c54192b2692c0485746d105203f991a46c112c6a7a71e0566d598a
- `spec.md` bc5b91a6a583cf0d204aebc9dcb4de5a0b10d28f273a6ecd4ebe6dfefab69345
- `task.json` 9a5bd9cdff6313e3506e111f0e26e7fb5247415b1622e3052c2675554e3a815d
