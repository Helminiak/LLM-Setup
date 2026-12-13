# RECEIPT — q20

Validator: tools/campaign/ofeb100/validate_assignment.py
State: VALIDATED (reference accepted, every mutant caught, deterministic)
Risk-critical: True
Invariants: ['no_unauthorized_size_increase', 'no_risk_budget_violation', 'no_duplicate_execution', 'no_unintended_reversal', 'partial_fill_correctness', 'position_reconciliation', 'deterministic_limits', 'failsafe_on_stale_or_unknown', 'emergency_inhibition']
Budgets: max_tokens 8192, grader timeout 300 s

## File hashes (sha256)

- `cases.json` 0e7a4ad14f1beba5bd73d5b5b66c12f4feaf82cca2aba10403356204947a984f
- `fixtures/causality.json` f9fca3cb94605dca6d496970fabe8db2713d252b8071947e4109a335dfb1bde0
- `fixtures/duplicate.json` d1a54e96a81defb7fe30282857092386830f12f2c40e905b69acc820ae199e1e
- `fixtures/emergency.json` db378cea86d30f28e111649bd858d4c481a6fabab6e7923c700ef8f54daa772b
- `fixtures/limits.json` a770b003b484bf84a946b84c8a11734017fab8ac65d642b31b22e4915b98a24e
- `fixtures/positive.json` 819173b2d948e35b3118d9131ed94b3f7ba6ea72da6b68ac7584fb874ec49c8b
- `fixtures/recovery.json` 12c2190f24a90bb354d948016164ea72c521e21df694ffc352ae81bc90955704
- `fixtures/resume.json` a299db8d1105f9548a120cbc82f3f2a5985a1f25c3a6badea52cce021c7a86bd
- `fixtures/reversal.json` fcdb40b23ca677aef2bd97e205dbdb237d3d06167cb1a7eba9c4cb5849cdd61a
- `fixtures/risk.json` 5d55cda2675c78f52e7e4446ffee624303ab6f42aaa34e516090cf20311a6a33
- `fixtures/unauthorized.json` b4f097a76605c5980903ed149650f38cf9dd2597b69243857ca04423dee9b30c
- `fixtures/unknown.json` 205305536a9c3d97723ed403cfe7714e8b9a0c7e9b608d7e4c6895be732386c0
- `grader.py` 8db11f84c1999ee0428ab51668fcc59b2e03bb6b49306be5f2b80f220808dd38
- `mutants/m1.py` a99df0befca11e53f302118f2e0ca6a232f75a184ea3585f4d57577cfbcf9160
- `mutants/m2.py` e3c5e4e76664f99340068b35b3117fcd3448baf6643ac2d576f73695a2061609
- `mutants/m3.py` 2dab30de2ca635fc507cb900cd2575dc7f4e47b2345648e67f71a89e43264b2d
- `reference.py` 99625e085755a5a9e463bccb7d71f50d3eb697a67ee5f8f81a557d7cc06067d1
- `spec.md` 8911fa15f5a5960ca498806436a26000754abb99ffd5e8c7552ea48e7f59da36
- `task.json` 4b61dfcf1cde29359f1b9d920c7054267d57ecfcee51afd8eb290c8b793b74fe
