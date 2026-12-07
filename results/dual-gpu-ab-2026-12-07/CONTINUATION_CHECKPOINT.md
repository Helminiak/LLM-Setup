# Continuation checkpoint — 2026-12-07 continuous engineering session

Written at ~13:58 ET. Endurance run in flight. Read this plus `reports/OWNER_PACKAGE_20261207.md`
and `reports/ENGINEERING_LEDGER_20261207.md` to resume without repeating work.

## Live state

| item | value |
|---|---|
| branch | `qualification/gsq-iq3s-20261207` in `/home/joe/LLM-Setup` |
| HEAD | `a48ad23` (local == remote, verified by fresh clone) |
| GPU0 lane | `qwen4-lane-gpu0-nvme.service`, :18997, alias `qwen4-iq4xs-q8engram-gpu0-qualification`, models under `/home/joe/models/uds-a/`, ~24.1 GiB |
| GPU1 lane | `gsq-iq3s-262144.service` (transient unit), :18999, alias `gsq-iq3s-candidate`, old-build IQ3_S `8f6eca99…`, ~25.2 GiB |
| guards | `qwenguard-gpu0` :19097→:18997, `qwenguard-gpu1` :19098→:18999, both systemd user units, **running pre-latest-code** |
| workers | `qwen4-worker-gpu0` → :19097; `gsq-worker-gpu1` → :19098 (model `gsq-iq3s-candidate`) |
| endurance | pid 2663967, `endurance2.py`, started 13:06, ends ~17:06, log `/home/joe/.local/state/qwenguard/endurance2.jsonl` |
| board | `gsq-rco-continuous`; cards t_78a51138 (WP01), t_9e2b5d9b/t_a88070cd (ENG01), t_07c0497d/t_64406c5a (ENG02), t_ce38071a/t_a9d869cb (ENG03) — all done |

## Do not repeat

- The 400 `Failed to tokenize prompt` investigation — solved; cause was `<__media_…__>` placeholders
  and literal `<|…|>` strings from `/props`. Fixed in the guard.
- Engram / IQ3_S fingerprint questions — resolved against the publisher's manifest. A's engram
  matches upstream. HOLD-07 retracted.
- IQ3_S vs IQ3_XXS — measured, tied. Don't re-run unless a wider task set is available.
- Mac deployment — negative result with two independent blockers. Documented.
- LoRA v4 — tested, accuracy-neutral, token effect promising but underpowered. Not adopted.
- Storage migration — done, 3.6× restart improvement verified.

## Next actions, in order

1. When endurance finishes (~17:06): `python3 results/dual-gpu-ab-2026-12-07/runners/analyse_endurance.py`
   and paste the numbers into §13 of `OWNER_PACKAGE_20261207.md`, replacing "running".
2. Restart both guards so the pending fixes go live (metrics lock, Content-Length hardening,
   emitted_chars): `systemctl --user restart qwenguard-gpu0 qwenguard-gpu1`. Verify health 200.
3. Run ENG04 (discriminating exact-integer task) on both models — card body already written at
   `wp/eng04_card.txt`, hidden suite at `wp/hidden/test_stats_hidden.py` (validated 21/21 against a
   reference and confirmed to fail a float-based implementation by 3 tests). Create cards, dispatch
   one per worker, grade with `WORKER_WS=<ws> python3 wp/hidden/test_stats_hidden.py`.
4. Repeat the frozen suite ≥5× per model with `runners/repeat_suite.py` to put a real interval on
   the IQ3_S vs IQ3_XXS tie, if time allows.
5. Update the owner package with ENG04 and repeats, commit, post to issue #36.

## Known-open items (do not silently close)

- **HOLD-01** A's exact-aggregation boundary — still open.
- **HOLD-08** models assert completion on failed work — partially controlled, not fixed.
- `v1_digit` vision: XXS 0/1 vs IQ3_S 1/1 on one observation; unrepeated.
- Profile `extra_body` is inert (documented in `REQUEST_ENFORCEMENT_20261207.md`); the guard is the
  real enforcement point.
- `e1_accept_timeout` is rubric-pending; excluded from the 16-case deterministic denominator.
- New-build IQ3_S was compared to old only as a build; a true MTP-depth sweep on the new build was
  not done.

## Environment gotchas

- `systemctl --user start gsq-iq3s-262144` fails after the unit is collected; recreate it with
  `systemd-run --user --unit=gsq-iq3s-262144 ... /home/joe/models/gsq-iq3/lane-gsq-iq3s.sh 262144
  --spec-type draft-mtp --spec-draft-n-max 2`.
- The GPU1 worker profile must name the alias the lane actually serves (`gsq-iq3s-candidate`), or
  requests fail.
- `hermes kanban create` takes the title positionally; there is no `--title`.
- A `hermes update` cannot pause the gateway while this supervisor session is live work; it waits
  ~31 min then proceeds without the pause, stranding worker dispatch. Expect that if it happens.
- Two guards serve both lanes; both must be restarted for code changes to take effect.
