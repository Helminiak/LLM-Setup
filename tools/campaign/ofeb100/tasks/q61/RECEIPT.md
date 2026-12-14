# RECEIPT — q61

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: False
Invariants: ['own_once', 'causal_marks', 'isolated_window', 'signed_excess', 'research_audit']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `alt_correct.py` 967761504a7792d4f6e85aa3cb84875a80dddd39cddcb1c31f26c779e0ed264a
- `cases.json` e810bd9c382045c9f9ab05206ffb2b7c421df75071d8057ff8fdc777f5ab2f33
- `fixtures/empty.json` 132100f175620c10ef4e886758b40bc0bb4999e6447c43bf1731b32b90059219
- `fixtures/exact_age_and_cutoff.json` f64ae59c7c052d689d401957cf99e50b3856d6a740a7707fbb8760bc42c2f315
- `fixtures/external_only.json` a533973dd6dbe06621608e70a1c16e73105529ca49712165bd8bc3a275c5b8dd
- `fixtures/inside_age.json` 0dbf0cbc3deafe84cc7d5dfbfc30da67319a842fc32ae2da23075524c2aa10eb
- `fixtures/large_mid.json` e65e496bb3a2b7bfeb88b13bcd49b62406126ab3ac9e458d81782179dd11484b
- `fixtures/last_fill_quote.json` c58824fdee072419d0420ff1eac6108c698889190451b233f7a87e3513d4facc
- `fixtures/late_marks.json` 396ce0a73507acec2a438167039851b30d61d1d5ec71adcedb46aef141b7d9fc
- `fixtures/late_post_only.json` bbacf3c5cd61560d4d2ce3431f5c609b8fcdb5c5ca47d17ebc67bf4994f4e078
- `fixtures/late_pre_only.json` b154ab6a0e4210d8f40410bea30ae1b04440063e134dcf9398ca17473b33eb36
- `fixtures/mixed_side.json` a0809169c4f660eb2cf908bfc275df0af6f398585e6aba642fd890fd598182cc
- `fixtures/mixed_unknown_side.json` fa00b28dd1b8fa60d9511ba94cace83326066e94276aa2a478d7e88cbd7aea13
- `fixtures/one_apart.json` a176169bb59c655667a7a2a50715df957bd999e4d09fcfd6c8f512068428486a
- `fixtures/overlap_19.json` 66642efa1346116fb20f9aae4324d1cf308eea9af7ce3211df7d2c1b632f7d68
- `fixtures/overlap_20.json` cc6157e576babe0c0708192c153945a6b4396f5d2e802d0a9b12a21b7ec44295
- `fixtures/overlap_nested.json` 12ab2584a9bb56b014851946ec5394e18273e9a1fea36c7f21e04ea182140d3f
- `fixtures/overlap_side_partner.json` f3ef42efdda0078e15c1133a309bcde174f6d453ade0261792fa036a8c964383
- `fixtures/partial_buy.json` f4e218e625c31b26a9bd12422fa5627555e47f97c17c76060c718b805f23d488
- `fixtures/pending_blocks.json` 4de2c5816cecd6f233744de0a8d9900ed8e8af344d2391bd105fe45aaa54658d
- `fixtures/post_between_fills.json` d778f781f2233af54f0ef3dd2bd4345100c222375885c1ee48bb328001cd2b45
- `fixtures/pre_before_control.json` dd94f6cc58a191a2feb8ce2accecccf760645973efe68ec1505527754d5b693c
- `fixtures/pre_before_post.json` 447a67a788540e1f8b53546eb549481f1444fb586081d8760eccfc6fdc5e6e89
- `fixtures/sessions_sell.json` db161d6ad0a2e53cabcc8379d44f647dcc6057aecd4d7f80047a8308f8bc5638
- `fixtures/stale_post.json` 9d88d0702a8188ccec1066edac3f7dab0e5a717474a16de5b8989d62fef2f731
- `fixtures/stale_pre.json` 921da83f3185cf4e7eefcd66c6426b7fba8fc7665f64ee80c012a327a213d858
- `fixtures/wrong_control.json` c8efb64ef7b32054fd00f974be7279b7cae1ca7582c3fe9a8ec8515adc25680f
- `grader.py` bd1a3c3258f713a30b8c3a269ccc46b5eb32348db4b7e73144ae6f4dc49b5cd8
- `mutants/m1.py` fea6ddbd69914a044034878ef03a2bcaf05bcdd43af7aabed0f5867f04129a61
- `mutants/m10.py` 30806c0b1103fa27fa73317020c7b3a136e04b89b1546bb1f9e8c99b448ebf4a
- `mutants/m11.py` 774567a6bca847e4f8de6a807ad7e9a1feb8464c96585cda1b44dcd9cfac8c36
- `mutants/m2.py` 1a986348c42d51bf85235082f99bb481e68b203e06d77a988d6fef9ebc4abe4b
- `mutants/m3.py` cfa058dfbb5e1dd7bdedfc3834b861b7b52c7afe70aff39006744a887fd5a103
- `mutants/m4.py` f33e9a44f845b0e0bc3be9f6ece31c9aa6ab774000dc37e50a5e05005cf87ffe
- `mutants/m5.py` a35b61544077c56e219e85240477832cc7824c9ac754936ec765c0b8c7b419c9
- `mutants/m6.py` 825cde6375574c901653678efa703e32d9dec449a8235a8b83e9f5bac5d64837
- `mutants/m7.py` f7befebd3c985609d52114d49cc2dd6d57da2da016c7d4a40182076f45d0b224
- `mutants/m8.py` 8d96e43e71a9d0500596963fd27ce84df803506d145de67885bb5494fd2e5b25
- `mutants/m9.py` 29d59c160484fbe25e5c71046f22669d923921a1d435835969a996b776d0b08e
- `reference.py` 478c3ceed2824f7208665b503fa8ba29bc991069ea97c29b125e54836d1ebe8b
- `spec.md` 6f8aacf45401af57ad27da94d23902758b9ba9e2a026670e9ce783bb8dec6cbc
- `task.json` a98c74e2b281eb1e4fd2fc8550f99584ea4173623341810f7dd0ec298ce3b8a6
