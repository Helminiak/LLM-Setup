# RECEIPT — q46

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: False
Invariants: ['causal_window', 'warmup_floor', 'es_tick_economics', 'hysteresis_band', 'budget_accounting', 'time_order']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `../../ofeb_child.py` 962f9302e2d300e47dd00ee8bbf8bf65279d31547de1de25b56c15a8000d7a7c
- `../../ofeb_harness.py` a9e2f21af5b0bb589cfc65f301754770badb2a6ea84fc1105b46101f4125155f
- `../../protocol.py` bfb786adeafc888548a18afad7a7dacedd6867052d049db20ab09b767b49f54b
- `../../validate_assignment.py` f071166cfa68461b5b5c6bea7136379c47edac44136cbf8c4667b43c6c12eb75
- `alt_correct.py` 9e4c6e1dfd44dd501a13478eb30b316b878be63f27e78f8889531848aeb10a1d
- `cases.json` ee76e1d094b1cd56d30f479eb78fd696770f4bac0a8a6d27f517cbb644543efa
- `fixtures/ambiguous_empty_obs.json` 287c27eef531f8484a6dd0135356d067f9b8e086a06678cd94d4c4eca58030b1
- `fixtures/boundary_budget_equal.json` 884a3e369e3ede6c99ecc8c2e3754be3e9cc73d31de0e91eba0e3739318a81e4
- `fixtures/boundary_enter_equal.json` 01295762e1296f5df75a4b71fbd140bd72878c9ff55e06b32b9025616e5aa5b1
- `fixtures/boundary_exit_equal.json` e05aa81e820f305f75c1a9e3afc07d70ae512fc5bd3b61b6dbaa70480363a889
- `fixtures/boundary_gap_low_persists.json` 05834dbf455385b5d231c83d05bdb2911ec6fe5fa96f95e834b037df60474be8
- `fixtures/boundary_time_order_shuffled.json` 3fd6e9be3d32e929f8350ae1e7ea1fce5cc0f6e91de6da212097b107c6c8696f
- `fixtures/boundary_warmup_exact.json` d31c1dff463d423077465f27bad239d8d32b1f747cb61305018b3acacfdd58ae
- `fixtures/boundary_warmup_spike.json` ff211a9f3d9d3c3576d32ddad46c3387788dc13fdf7e9e6a5f2161fe9d5e1229
- `fixtures/boundary_zero_budget_flat.json` 06b6c6d973348040643f156b35a53233722dc41a5c43c93772d78c9650cdc1fd
- `fixtures/causality_peek.json` 94c9ef67a343d6378166b090721891148ddacebda1287ec25f4e75472a18a778
- `fixtures/interaction_invalid_precedence.json` b2c08a739baef49eebbefa8d32f23d9c05ffc64acac28e9937ec035a28549250
- `fixtures/interaction_shuffled_exact_window.json` 22dcb80ffd093bde2d3baea84ac5b55a12f46a1049bbd79a35a62c8f069110ee
- `fixtures/negative_budget_exceeded.json` 6cbeba5d041f5bfa93d9482af49e69777047881ed56e4e36029b98b6345497ce
- `fixtures/negative_invalid_band.json` 0506c419d929e538cb6ad7f44e6ab8f2863b76dfbb5d0984dc330d0c08345c6d
- `fixtures/negative_unknown_leg.json` 8b1b8ab9abb868c41c404e511955b359f00825096acc61c6f826a32dcdb25a3e
- `fixtures/positive_outright_roundtrip.json` 7e48862bd7232d2cefabf8b1fdc15547882f9f1b3f66ec527c072bb3cedfe14d
- `fixtures/positive_spread_cents.json` 57f96e0b6c558ba54b80adca4762cbe525beb8aacd65964fdbbeb32651db5aba
- `grader.py` ba3479b09a7cf646d6910403a7433321adfbf5f119006220815301f8d22d39c7
- `mutants/m1.py` ef4e34245509f6ddafd8d70412fc340ad451bec1533033b3468f29ff2b7fe590
- `mutants/m2.py` 74127516223de16d1bac7496c919d6762cce53f0212e2bfd7d998dea892fa48d
- `mutants/m3.py` 52c5986218f8c7a3aa6259f7e25dc532f1d3f8e12c681ade8e132879033adb2a
- `mutants/m4.py` fc250f2d90e9be32e535661d996e515d6007c44df0be92288ab9cfbf7c73e425
- `mutants/m5.py` d934240010802390f222f13d826cd7bf2022f2ddcc27baf56ba0c83d11958e3b
- `mutants/m6.py` f4a21573a67d361d1fb23681a39959dcf44e98253592a840fe3967b9763da0af
- `mutants/m7.py` 5e135168d6ab77c959c4d7c9f550310cf7ab0285a953c7b0ce738ed139aae2fd
- `mutants/m8.py` cf876647f8db57ce857438ef7d5f32c5949ed77e255a6ebedf772f7d9a3892a0
- `reference.py` 545f78192708a5e1d903c06391e81bd4e97161307163da59dd5ea4820ca0cc6d
- `spec.md` 47dd40e22637e19e4cd913629ee1c4a7d9646955bacd6853a6ca78b545195a6e
- `task.json` 218accfde9ca5b65be6c95534819353b9afc3091ef86973d2dcbb6da62ac9951
