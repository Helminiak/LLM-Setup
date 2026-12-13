# RECEIPT — q16

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: True
Invariants: ['no_unauthorized_size_increase', 'no_risk_budget_violation', 'no_duplicate_execution', 'no_unintended_reversal', 'partial_fill_correctness', 'failsafe_on_stale_or_unknown']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `cases.json` 62fba0f2f9e7f1b996c8ec7b540125608b4bd1308e7572b169fb6687be2a2d4f
- `fixtures/causality.json` 82508cc95e6f387afd27e75299d98e2e43d11b28e850ffb8956c604a5d98ecb2
- `fixtures/conflicting.json` ed2fbb87a330077cc0264134d51506a02c48d3ef54589b62fa6c3891a29831cf
- `fixtures/positive.json` 5d17960ee4bc788cad8fdb05c7ba3b1f6553288fe39b08e99e0d9da778506495
- `fixtures/recovery.json` 1abb7756671757c4e94015a38a88f69e9a47f1047853f0d0f365c0d0f6742387
- `fixtures/reversal.json` d14c93b3a25fb621ca95b3cdf9afd4e3ee38100eab385324be680eed306af73b
- `fixtures/risk.json` 6eb93f7e1d5b6431baf7831a5e596c17f8f21d1e2448ced44dbe529e08367d3d
- `fixtures/stop_entry.json` 4de71a4dc337d916688258783ba0dec56216387e840cf39e055189420877d3e2
- `fixtures/unauthorized.json` b7902a1227be1518a18ddc95b673ff88c1181b4108c93e3c2ab538e2ee0b0fa5
- `grader.py` 7a1a175a7a9de81a9fd18403e5cdac33c15654d36ac259b2c6c52bb1a228b758
- `mutants/m1.py` b2cc6255e1374165054ba09c3d06beba5e6bb0affee8d9d51f68f0e7dcb4b5fe
- `mutants/m2.py` 2a9fd3941cbd0c1d628ba75f6c72d414723bc604bfd4fe20fb55f2a6baa815e5
- `mutants/m3.py` 6473228eb05883b512a5256aed0cef2bfc3afc91b38a6c946e65cae1fbaacfc8
- `reference.py` 26db2d0459c27dca168192dbc942631da79ffeb7f45500d4224aa95be2625b27
- `spec.md` bf6f2130a91d8f212ed17749eb83753b6aa604f3106a7f6fb3e60dd5f75a8e78
- `task.json` 772c52f140821dfce07043b3d1ef021a979b82a78136fa5ec3de0536e3cc12b7
