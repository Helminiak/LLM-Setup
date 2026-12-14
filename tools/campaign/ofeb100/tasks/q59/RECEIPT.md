# RECEIPT — q59

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: False
Invariants: ['visible_prefix', 'record_integrity', 'version_lineage', 'profile_verdict']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `alt_correct.py` f11280826197078f10fd574aaf941c56bcdb2076bfa1a8be2f6f6a1ec6503cb2
- `cases.json` 3b5ed3ca528a7cc55118a4508062992494eedbd14a98c89507bb20680c4c91b9
- `fixtures/conflict_boundary.json` b35b81be2b5ab41738133935fce4b99a4c19b935461c0d8c54d3b46258714225
- `fixtures/conflict_qty_only.json` 3ef7da2068c32ee8eb1f836fc9b2d507451b48f18ee9262639642894e343b925
- `fixtures/conflict_ticks_only.json` 1a5b749d804c7c2e245cbb9b7081b9f036fc24066908be3b609e31921b3defad
- `fixtures/conflict_trade_only.json` 44d5ec0db99695887c52c8beaa9a928da2b22566689b9a9b1ff62268f6c0a689
- `fixtures/duplicate_and_aggregate.json` f0b86be3d7a8befafaeeb3af8dfed31894c6b402ddac62e299e7919054e57bb3
- `fixtures/empty_journal.json` eeefe349e83d9caef904f4cb0fc16c729c28e36813b3e8a134dbda2fdda2557c
- `fixtures/gap_before_conflict.json` 303fcb79e21ed0c5381a5c4a3616fd5f35eb290069b4800c439ec12c5bcd7a0b
- `fixtures/late_repair_boundary.json` 7f54c193ffb3d9b79fe059adb1df7ef762bbf0f423845112f8fdedf94121c0f5
- `fixtures/no_decisions.json` 224444b51bf50b210a1d4f7fb7c4b94ec306667359f9744f546b2587112a153f
- `fixtures/receipt_not_source.json` 04b21565bb98476b99cc57c0d729b60a9be5f6237f66657a7bc96535690e9cc9
- `fixtures/replace_in_sequence.json` ee805874c7babcac44910a70c119c22b0ffada427bde4eae14a949257c243c16
- `fixtures/single_contract_margin.json` b54e460a9377da49e3d036311402d125fd3169463d4cf2b75c7b56909fa3b041
- `fixtures/tie_boundary.json` 3f166a238ba1ce815db654e261b1e542d0cc34b538442968121bc42920cd80fd
- `fixtures/unconsumed_correction.json` 3711add8e7a6d2cddb2b4a6a740c6ddde9103bfc6a37d7ec9abc2b481dceefcd
- `fixtures/withdraw_and_reinstate_boundary.json` b2df5685d65b23e97e765a41074b0ba045d350afa0c72842e2a298ddba7b77ff
- `grader.py` 3897fd7502a46cfacce395069f33736604eda4a5b8c8cd6cc8bd4cb4504ef4ba
- `mutants/m1.py` cc9148418ae706f2c3a894ed44c9c4115274ac4bb8176293fc0f080cdf66200c
- `mutants/m2.py` 8406f724d0d893a4e5ef565f638e94eb5761a8880318f6457d6f2c4df25b139b
- `mutants/m3.py` 2a9dfd5d4f1fa54dc405795ee69204e91b265ea1659dfb205c280d66bf67d43e
- `mutants/m4.py` 2677e5aa48c74f216e626e9c77a696142250a59985162f14075d4fef293bfc9b
- `mutants/m5.py` 7ee97cc78018a6b8fbed27146ad7a07f16dd2c273b772e7117eb2eb98f93b655
- `mutants/m6.py` 4ecf4eabddf76a7b7a6b25d43536cc91d694e075ad8a7e40cb8a904e8e379a0f
- `reference.py` 22baf6082463b7b4704349a28b0d0b9affc3254fe5cca679f2f46fbce43b2b44
- `spec.md` bcf53c0e785827e695d3eacd805e6420378560482bacaf9c5a04edaf8c1fbdc5
- `task.json` 5d6c1c4956831ab083e479594d22d53097dac40fabd653e71138ba96cb28f488
