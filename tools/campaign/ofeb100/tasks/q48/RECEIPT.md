# RECEIPT — q48

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: False
Invariants: ['causal_selection', 'staleness_abstention', 'tick_economics', 'widening_threshold', 'signal_cost_rule']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `alt_correct.py` 7f94535a1ed73e80484d9b8a0df0d548ffb324b3938372ad12bb3ddcfd161ad5
- `cases.json` 0f4a3df6495c7c85c1ea71142bd96d7b3d5a9919d53868bf8c78c9b5bb5c5480
- `fixtures/age_equals_max.json` 8ce463df33c2aa8246423c76f1486ae1617041eeedd340a2394b7e5925c34f83
- `fixtures/age_one_over_max.json` c4a03f73a4ded4f27bbd9b4afaceb29be3631b059062af66ea0181dac65fbdeb
- `fixtures/calendar_boundary_net_zero.json` eaa8ff1073ca444584f86ca465689923f0401d1458d4794cb4adcb1858855422
- `fixtures/calendar_cost_sell.json` 72c0133aa35c8fe9aab6b9852598e33648f4b35f1a25b1376cf88695f40e63e6
- `fixtures/empty_quotes.json` 228e02f7c417dde670c5eb6b023d221eebced44304473e85d462205d8f643612
- `fixtures/future_quote_only.json` 17561754ac29d01053e3463836d6765a7db5609a81448f8217599788716693a3
- `fixtures/future_wider_quote_ignored.json` dd5bec3c630ccceabb7df8ba202f3126760c001e09fec1fef90d5dd958351815
- `fixtures/invalid_instrument.json` be6bbc887bf02707bb9dd9a22e12456b8c274170c58202fde75d33e80013d110
- `fixtures/narrow_spread.json` 024d774cf8da9583ef008f88c39fecc45fe147d209d180de730172d95eaa5ab5
- `fixtures/outright_boundary_net_zero.json` 3bd284ec5860ff59eb3f69eced49ff4810dab1ed2d912c3e1505a72a0ec7f78a
- `fixtures/outright_signal_buy.json` 6c24cc1da4a5ddd7cec32c0ee48ed1e30cc05f4dfe06324763d544a52deb7b1d
- `fixtures/quote_at_decision_exact.json` 39271f27b00ecdc2b545c00befe79de6f7997e0b895207674a8b4b598630f5eb
- `fixtures/spread_equals_baseline.json` d60e144c211faf8d63a5335a8f0168ada6d28ccba1f52b8dd1297e2d1e47e362
- `fixtures/spread_one_over_baseline.json` 88d1a329260f9ec299effa561165bb0bdf5f93db1c3bd4d02f90cb1a2d36e603
- `grader.py` 3ebcbfaa9030c423c65f6a4687e27deeac18ca2dfd55a0b6f0de7e686b0ef26f
- `mutants/m1.py` 2bb6a1390c573005796e0db011b8324a02a681b58eafaffcc922f5182afafa17
- `mutants/m2.py` 261bf24201239cd42e135a5e0a4879f622ac101862960f26eb5b24a4b31efb89
- `mutants/m3.py` 5142115a0be3b1fc062acdbb1a5eedc274261ec96dfd239bbae3ae5776ddafa9
- `mutants/m4.py` 64b2ccbe24791129a95a87184c09b2c814513b3500a488563f8d073fdccfee62
- `mutants/m5.py` 7308e6ec60cff8d9d868aedfaedd4384c0208751acdc4ad95f2429baf45dbe6b
- `reference.py` 293dbd428016525fe4b1ee2984bf8430204d46ee4f64723d7898f09a95c4b9f1
- `spec.md` d8017c0052e0709ad5049a8e0c61883b44fc99d2cff055e94a4e0a764240917b
- `task.json` b75aa762ae3becb001f8b5a97c06bb8df819901f16807eba069f267e5708f500
